import unittest
from datetime import datetime, timedelta, timezone
from daily_handoff import build, read_history
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import os
import subprocess

NOW = datetime(2026, 12, 5, 2, tzinfo=timezone.utc)


def report(hours=0, **extra):
    return dict(generated_at=(NOW-timedelta(hours=hours)).isoformat(), status="ok",
                new_candidates=[], chinese_new_candidates=[], **extra)


def packet(current, history=(), **extra):
    return build(current, NOW, history, repository="lican1213/academic-research-radar",
                 run_id="123", head_sha="abc", outcome=extra.pop("outcome", "success"), **extra)


class HandoffTests(unittest.TestCase):
    def test_latest_empty_does_not_hide_overwritten_candidates(self):
        old = report(12)
        old["new_candidates"] = [{"id": "doi:10.1234/a", "title": "same", "authors": ["A"], "abstract": "do not copy"},
                                 {"id": "doi:10.1234/b", "title": "same", "authors": ["B"]}]
        older = report(49)
        result = packet(report(), [("good-sha", old), ("outside", older)])
        self.assertEqual(result["current"]["new_candidates"], [])
        self.assertEqual(len(result["history"]), 1)
        self.assertEqual(result["history"][0]["data_commit"], "good-sha")
        self.assertEqual(len(result["history"][0]["new_candidates"]), 2)
        self.assertNotIn("abstract", result["history"][0]["new_candidates"][0])

    def test_failed_or_unchanged_input_cannot_be_marked_fresh(self):
        current = report(12)
        self.assertFalse(packet(current, previous_generated_at=current["generated_at"])["current_is_new_output"])
        self.assertFalse(packet(report(49))["current_is_new_output"])

    def test_source_failure_is_not_zero_coverage(self):
        current = report()
        current["chinese_journals"] = {"x": {"journal": "X", "status": "catalog_only",
                 "coverage_kind": "issue_only", "article_snapshot": [], "rss": {"status": "failed"}}}
        current["source_status"] = {"chinese_journals": {"status": "degraded", "errors": ["failure"],
                                     "journals": current["chinese_journals"]}}
        result = packet(current, gaps=[{"reason": "history unavailable"}])
        self.assertEqual(result["history_status"], "partial")
        self.assertEqual(result["journals"][0]["status"], "catalog_only")
        self.assertEqual(result["journals"][0]["rss"]["status"], "failed")
        self.assertEqual(result["journals"][0]["snapshot_counts"]["current_issue"], 0)
        self.assertNotIn("journals", result["source_status"]["chinese_journals"])

    def test_other_profile_history_is_not_inherited(self):
        current = report(research_profile={"revision": "new"})
        old = report(5, research_profile={"revision": "old"})
        self.assertEqual(packet(current, [("old", old)])["history"], [])

    def test_bad_history_reports_gap(self):
        old = report()
        old["generated_at"] = None
        result = packet(report(), [("bad", old)])
        self.assertEqual(result["history_status"], "partial")
        self.assertEqual(result["history_gaps"][0]["commit"], "bad")

    def test_36h_freshness_not_48h_history(self):
        self.assertFalse(packet(report(37))["current_usable"])
        self.assertEqual(len(packet(report(), [("recent", report(37))])["history"]), 1)

    def test_replayed_old_output_with_different_timestamp(self):
        result = packet(report(1), scan_started_at=(NOW-timedelta(minutes=2)).isoformat())
        self.assertFalse(result["current_is_new_output"])
        self.assertFalse(result["current_usable"])

    def test_failed_scan_cannot_be_usable_even_if_fresh(self):
        result = packet(report(), outcome="failure")
        self.assertTrue(result["current_is_new_output"])
        self.assertFalse(result["current_usable"])
        failed = report()
        failed["status"] = "failed"
        self.assertFalse(packet(failed)["current_usable"])
        degraded = report()
        degraded["status"] = "degraded"
        self.assertTrue(packet(degraded)["current_usable"])

    def test_naive_timestamp_and_non_object_history(self):
        current = report()
        current["generated_at"] = "2026-12-05T01:59:00"
        result = packet(current, [("bad", [])])
        self.assertFalse(result["current_is_new_output"])
        self.assertEqual(result["history_status"], "partial")

    def test_raw_blob_identity_retained(self):
        self.assertEqual(packet(report(), latest_blob_sha="blob")["latest_blob_sha"], "blob")

    def test_real_git_history_including_corrupt_snapshot(self):
        with TemporaryDirectory() as tmp:
            def run(*args, at=NOW):
                env = dict(os.environ, GIT_AUTHOR_DATE=at.isoformat(),
                           GIT_COMMITTER_DATE=at.isoformat())
                return subprocess.check_output(["git", *args], cwd=tmp, env=env,
                                               text=True, stderr=subprocess.PIPE).strip()
            run("init", "-q")
            run("config", "user.name", "Test")
            run("config", "user.email", "test@example.invalid")
            data = Path(tmp) / "data"
            data.mkdir()
            path = data / "latest.json"
            old = report(50)
            path.write_text(json.dumps(old))
            run("add", ".")
            run("commit", "-qm", "outside", at=NOW-timedelta(hours=50))
            recent = report(12)
            recent["new_candidates"] = [{"id": "doi:10.1234/a", "title": "old candidate"}]
            path.write_text(json.dumps(recent))
            run("commit", "-qam", "candidate", at=NOW-timedelta(hours=12))
            sha = run("rev-parse", "HEAD")
            path.write_text("broken")
            run("commit", "-qam", "corrupt", at=NOW-timedelta(hours=11))
            path.write_text(json.dumps(report(1)))
            run("commit", "-qam", "empty", at=NOW-timedelta(hours=1))
            with patch("daily_handoff.git", side_effect=run):
                history, gaps = read_history(NOW, "lican1213/academic-research-radar")
            result = packet(report(), history, gaps=gaps)
            self.assertEqual(result["history_status"], "partial")
            self.assertEqual(len(result["history"]), 2)
            self.assertEqual(next(x for x in result["history"] if x["data_commit"] == sha)
                             ["new_candidates"][0]["id"], "doi:10.1234/a")

    def test_partial_rss_issue_count_survives_without_toc_promotion(self):
        current = report(chinese_journals={"management_world": {
            "journal": "管理世界", "issue": "2026-11", "status": "rss_only",
            "coverage_kind": "issue_only", "article_snapshot": [],
            "article_link_count": 0, "rss": {"status": "ok",
                "article_count": 6, "current_issue_article_count": 4}}})
        row = packet(current)["journals"][0]
        self.assertEqual(row["rss"]["current_issue_article_count"], 4)
        self.assertEqual(row["coverage_kind"], "issue_only")
        self.assertEqual(row["article_link_count"], 0)

    def test_daily_entry_points_to_history_and_original_evidence(self):
        root = Path(__file__).resolve().parents[1]
        readme = (root / "README.md").read_text(encoding="utf-8")
        template = (root / "docs/CHATGPT_DAILY_TASK_TEMPLATE.md").read_text(encoding="utf-8")
        entry = readme.split("### 日报冷启动", 1)[1].split("\n### ", 1)[0]
        for field in ("data/daily_handoff.json", "data/latest.json", "latest_blob_sha",
                      "current_usable", "history", "history_gaps", "article_snapshot",
                      "source_attempts", "rss"):
            self.assertIn(field, entry)
        self.assertIn("日报冷启动", template)
        self.assertIn("data/daily_handoff.json", template)
        self.assertIn("只使用我的 Fork", template)

    def test_cold_start_chinese_history_and_rss_are_distinct(self):
        # Reconstructed counts from the 2026-12-12 production readback;
        # not a live scan or proof of individual article reachability.
        old = report(24)
        old["chinese_new_candidates"] = [
            {"id": f"journal:world_economy:{i}", "journal": "世界经济",
             "issue": "2026-12", "event_type": "first_seen_in_toc",
             "published_at": None, "date_verified": False}
            for i in range(7)
        ]
        current = report(chinese_journals={"management_world": {
            "journal": "管理世界", "status": "rss_only", "issue": "2026-11",
            "coverage_kind": "issue_only", "article_link_count": 0,
            "article_snapshot": [], "rss": {"status": "ok", "article_count": 6,
                                                "current_issue_article_count": 6}}})
        result = packet(current, [("previous", old)])
        self.assertEqual(result["current"]["chinese_new_candidates"], [])
        self.assertEqual(len(result["history"][0]["chinese_new_candidates"]), 7)
        row = result["journals"][0]
        self.assertEqual(row["article_link_count"], 0)
        self.assertEqual(row["snapshot_counts"]["verified_links"], 0)
        self.assertEqual(row["rss"]["current_issue_article_count"], 6)
