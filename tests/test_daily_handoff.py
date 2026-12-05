import unittest
from datetime import datetime, timedelta, timezone
from daily_handoff import build

NOW = datetime(2026, 12, 5, 2, tzinfo=timezone.utc)


def report(hours=0, **extra):
    return dict(generated_at=(NOW-timedelta(hours=hours)).isoformat(), status="ok",
                new_candidates=[], chinese_new_candidates=[], **extra)


def packet(current, history=(), **extra):
    return build(current, NOW, history, repository="lican1213/academic-research-radar",
                 run_id="123", head_sha="abc", outcome="success", **extra)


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
