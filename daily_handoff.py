"""Read-only, compact evidence handoff for the daily research task."""
from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

LATEST = "data/latest.json"
CANDIDATES = ("new_candidates", "chinese_new_candidates",
              "chinese_historical_backfill_leads")
FIELDS = ("id", "title", "authors", "url", "doi", "source", "sources", "venue",
          "type", "published_at", "metadata_created_at", "event_at", "event_type",
          "version", "project", "prefilter_score", "change", "alternate_ids",
          "journal", "issue", "first_observed_at", "toc_online_at", "rss_event_at",
          "date_verified", "link_verified", "url_scope", "role")


def git(*args):
    return subprocess.check_output(["git", *args], text=True, encoding="utf-8",
                                   stderr=subprocess.PIPE).strip()


def timestamp(value):
    when = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if when.utcoffset() is None:
        raise ValueError("timestamp requires timezone")
    return when.astimezone(timezone.utc)


def pick(row, fields):
    return {key: row[key] for key in fields if key in row}


def revision(report):
    return report.get("research_profile", {}).get("revision", "")


def snapshot(report, commit=None):
    result = pick(report, ("generated_at", "status", "since", "scanned_candidates",
                           "prefilter_pass_count", "research_profile"))
    result["data_commit"] = commit
    for key in CANDIDATES:
        result[key] = [pick(row, FIELDS) for row in report.get(key, [])]
    return result


def source_summary(report):
    sources = {}
    for name, source in report.get("source_status", {}).items():
        sources[name] = pick(source, ("status", "queries_ok", "queries_total",
                                     "records", "errors", "article_level_ok",
                                     "article_level_total", "rss_health"))
        if "ncpssd_topic_index" in source:
            sources[name]["ncpssd_topic_index"] = pick(
                source["ncpssd_topic_index"],
                ("status", "queries_ok", "queries_total", "records", "errors"))
    return sources


def journal_summary(report):
    result = []
    for journal in report.get("chinese_journals", {}).values():
        row = pick(journal, ("journal", "issue", "last_known_issue", "status",
                             "coverage_kind", "source_kind", "url", "article_link_count",
                             "issue_metadata_count", "reason", "source_attempts"))
        articles = journal.get("article_snapshot")
        if articles is not None:
            row["snapshot_counts"] = {
                "total": len(articles),
                "current_issue": sum(a.get("role") == "current_issue" for a in articles),
                "historical_or_unbound": sum(a.get("role") == "historical_or_unbound" for a in articles),
                "verified_links": sum(a.get("link_verified") is True for a in articles),
                "verified_dates": sum(a.get("date_verified") is True for a in articles),
            }
        else:
            row["snapshot_counts"] = None
        row["rss"] = pick(journal.get("rss", {}), ("status", "article_count", "reason", "url", "source", "latest_event", "latest_issue", "current_issue_article_count", "attempts"))
        result.append(row)
    return result


def build(report, now, history, *, repository, run_id, head_sha, outcome,
          previous_generated_at=None, gaps=(), scan_started_at=None, latest_blob_sha=None):
    """Preserve events separately; don't silently merge similar titles or mutate ledgers."""
    cutoff = now - timedelta(hours=48)
    errors = list(gaps)
    prior = []
    for commit, old in history:
        if not isinstance(old, dict):
            errors.append({"commit": commit, "reason": "historical report is not an object"})
            continue
        if revision(old) != revision(report):
            continue
        try:
            when = timestamp(old["generated_at"])
        except (KeyError, ValueError, AttributeError, TypeError):
            errors.append({"commit": commit, "reason": "invalid historical generated_at"})
            continue
        if cutoff <= when <= now:
            prior.append(snapshot(old, commit))
    generated = report.get("generated_at")
    fresh = False
    try:
        when = timestamp(generated)
        start = timestamp(scan_started_at) if scan_started_at else now - timedelta(hours=36)
        fresh = (max(start, now - timedelta(hours=36)) <= when <= now
                 and generated != previous_generated_at)
    except (ValueError, AttributeError, TypeError):
        pass
    return {
        "schema_version": 1, "repository": repository,
        "built_at": now.isoformat(), "window_start": cutoff.isoformat(),
        "run_id": run_id, "head_sha": head_sha, "scan_outcome": outcome,
        "current_is_new_output": fresh,
        "current_usable": fresh and outcome == "success" and report.get("status") in ("ok", "degraded"),
        "scan_started_at": scan_started_at, "latest_blob_sha": latest_blob_sha,
        "current": snapshot(report),
        "source_status": source_summary(report), "journals": journal_summary(report),
        "prefilter_diagnostics": [pick(row, ("title", "project", "score", "source", "event_at", "url"))
                                  for row in report.get("prefilter_diagnostics", [])],
        "history_status": "partial" if errors else "complete_for_visible_commit_history",
        "history_gaps": errors, "history": prior,
        "note": "Metadata only; candidate events are not publication dates or delivered recommendations. "
                "History coverage is relative to build time, not report delivery time. "
                "Confirm run conclusion and data commit independently; supplement official sources.",
    }


def read_history(now, repository):
    cutoff = (now - timedelta(hours=48)).isoformat()
    gaps = []
    history = []
    try:
        if git("rev-parse", "--is-shallow-repository") == "true":
            gaps.append({"reason": "shallow git history"})
        commits = git("log", "--first-parent", "--since-as-filter=" + cutoff,
                      "--format=%H", "--", LATEST).splitlines()
    except (OSError, subprocess.CalledProcessError) as exc:
        return [], [{"reason": "git history unavailable: " + type(exc).__name__}]
    for commit in commits:
        # A fork must not inherit the upstream user's old candidate events.
        if repository != "lican1213/academic-research-radar":
            try:
                marker = json.loads(git("show", commit + ":data/fork_initialized.json"))
                if marker.get("repository") != repository:
                    continue
            except subprocess.CalledProcessError:
                # Missing marker is expected in pre-bootstrap inherited commits.
                continue
            except (ValueError, OSError, AttributeError):
                gaps.append({"commit": commit, "reason": "fork marker unreadable"})
                continue
        try:
            history.append((commit, json.loads(git("show", commit + ":" + LATEST))))
        except (subprocess.CalledProcessError, ValueError, OSError) as exc:
            gaps.append({"commit": commit, "reason": type(exc).__name__})
    return history, gaps


def main():
    now = datetime.now(timezone.utc)
    repository = os.environ["GITHUB_REPOSITORY"]
    report = json.loads(Path(LATEST).read_text(encoding="utf-8"))
    try:
        previous = json.loads(git("show", "HEAD:" + LATEST)).get("generated_at")
    except (subprocess.CalledProcessError, ValueError, OSError):
        previous = None
    history, gaps = read_history(now, repository)
    packet = build(report, now, history, repository=repository,
                   run_id=os.environ["GITHUB_RUN_ID"], head_sha=os.environ["GITHUB_SHA"],
                   outcome=os.environ["SCAN_OUTCOME"], previous_generated_at=previous,
                   gaps=gaps, scan_started_at=os.environ["SCAN_STARTED_AT"],
                   latest_blob_sha=git("hash-object", LATEST))
    output = Path("data/daily_handoff.json")
    tmp = output.with_suffix(".tmp")
    tmp.write_text(json.dumps(packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(output)
    print(f"handoff: {len(history)} snapshots, {output.stat().st_size} bytes, "
          f"history={packet['history_status']}, fresh={packet['current_is_new_output']}")
    return 0 if packet["current_usable"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
