import unittest
from datetime import datetime, timezone
from xml.sax.saxutils import escape
import socket
import urllib.error
import chinese_journals as cj

NOW = datetime(2026,12,7,1,tzinfo=timezone.utc)


def xml(journal, url, date="Wed, 02 Dec 2026 07:59:59 GMT", title="耐心资本与企业国际知识产权布局"):
    return ("<rss><channel><title>" + escape(journal) + "</title><item><title>" +
            escape(title) + "</title><link>" + escape(url) + "</link><pubDate>" +
            escape(date) + "</pubDate></item></channel></rss>").encode()


def broken(_):
    raise urllib.error.URLError(socket.gaierror(-2,"DNS failed"))


class RSSFallbackTests(unittest.TestCase):
    def test_publisher_independent_of_cnki(self):
        data = xml("《财经研究》最新文章","https://qks.sufe.edu.cn/J/CJYJ/Article/Details/abc-123")
        rows, info = cj.read_rss_sources("finance_economics","财经研究",NOW,"2026-10",
                                        cj.ScanHostBudget(),lambda _:data,broken)
        self.assertEqual(info["source"],"publisher_rss")
        self.assertEqual(info["status"],"ok")
        self.assertEqual(len(info["attempts"]),1)
        self.assertEqual(rows[0]["rss_event_at"],"2026-12-02")
        self.assertNotIn("published_at",rows[0])

    def test_stale_200_feed_is_not_recovery(self):
        data = xml("经济研究","https://d.wanfangdata.com.cn/periodical/jjyj202605009",
                   "Tue, 19 May 2026 16:00:00 GMT")
        rows, info = cj.read_rss_sources("economic_research","经济研究",NOW,"2026-10",
                                        cj.ScanHostBudget(),lambda _:data,broken)
        self.assertEqual(rows,[])
        self.assertEqual(info["status"],"stale")
        self.assertEqual(info["latest_issue"],"2026-05")
        self.assertEqual([x["status"] for x in info["attempts"]],["stale","failed"])

    def test_recent_event_on_old_issue_is_stale(self):
        data = xml("经济研究","https://d.wanfangdata.com.cn/periodical/jjyj202605009")
        rows, info = cj.read_rss_sources("economic_research","经济研究",NOW,"2026-10",
                                        cj.ScanHostBudget(),lambda _:data,broken)
        self.assertEqual(rows,[])
        self.assertEqual(info["status"],"stale")

    def test_wanfang_fresh_bound_link(self):
        data = xml("管理世界","https://d.wanfangdata.com.cn/periodical/glsj202611001")
        rows, info = cj.read_rss_sources("management_world","管理世界",NOW,"2026-11",
                                        cj.ScanHostBudget(),lambda _:data,broken)
        self.assertEqual(info["status"],"ok")
        self.assertEqual(info["latest_issue"],"2026-11")
        self.assertEqual(len(rows),1)

    def test_wrong_journal_opaque_and_foreign_links_rejected(self):
        for journal,url,code in [
            ("世界经济研究","https://d.wanfangdata.com.cn/periodical/sjjj202611001","sjjj"),
            ("世界经济","https://d.wanfangdata.com.cn/periodical/sjjjyj202611001","sjjj"),
            ("世界经济","https://d.wanfangdata.com.cn/periodical/qk_abc","sjjj"),
            ("世界经济","https://evil.test/periodical/sjjj202611001","sjjj")]:
            with self.subTest(journal=journal,url=url):
                with self.assertRaises(ValueError):
                    cj.parse_rss(xml(journal,url),"世界经济",source="wanfang_rss",code=code)

    def test_future_or_unknown_dates_never_mark_fresh(self):
        for date in ("not a date","Tue, 01 Dec 2027 12:00:00 GMT"):
            rows, info = cj.read_rss_sources("economic_research","经济研究",NOW,"2026-10",
                cj.ScanHostBudget(),lambda _:xml("经济研究","https://d.wanfangdata.com.cn/periodical/jjyj202610001",date),broken)
            self.assertEqual(rows,[])
            self.assertEqual(info["status"],"stale")

    def test_source_failure_does_not_block_other_domain(self):
        calls = []
        def getter(url):
            calls.append(url)
            if "qks.sufe" in url:
                raise urllib.error.URLError(socket.gaierror(-2,"DNS failed"))
            return xml("财经研究","https://d.wanfangdata.com.cn/periodical/cjyj202612001")
        rows, info = cj.read_rss_sources("finance_economics","财经研究",NOW,"2026-10",
                                        cj.ScanHostBudget(),getter,broken)
        self.assertEqual(info["source"],"wanfang_rss")
        self.assertEqual(len(calls),2)
        self.assertEqual([x["status"] for x in info["attempts"]],["failed","ok"])


class SUFEHomeTOCTests(unittest.TestCase):
    URL = "https://qks.sufe.edu.cn/J/CJYJ.html/CN"
    TITLE = "政府官员调研与企业供应链韧性"
    ARTICLE = "/J/CJYJ/Article/Details/ti0qsYVw-RPuF-Kcde-qMdh-kU0FNOXER0pH"

    def fixture(self, count=1, row=None, second_issue=10, boundary=True):
        # Minimal reconstruction of the public 2026-12-08 rendered structure,
        # not a captured raw response or a claim of live runner access.
        if row is None:
            row = f'<a href="{self.ARTICLE}">{self.TITLE}</a>'
        return (f'<h1>财经研究</h1><div>ISSN 1001-9952</div>'
                f'<div>2026年第10期 共 {count} 篇 选择年份</div>'
                f'<a>2026 第09期</a><div>2026年第{second_issue}期 共 {count} 篇</div>'
                + row + ('<h3>本刊检索</h3>' if boundary else '')
                + '<h3>新闻动态</h3><p>2026年第12期预告</p>'
                + '<a href="/J/CJYJ/Article/Details/older-paper-12345">历史文章不能冒充本期文章</a>').encode()

    def parse(self, data):
        return cj.parse_toc(data, journal="财经研究", kind="publisher", url=self.URL)

    def test_bounded_issue_ignores_future_news_and_history(self):
        issue, date, rows = self.parse(self.fixture())
        self.assertEqual(issue, "2026-10")
        self.assertIsNone(date)
        self.assertEqual([x["title"] for x in rows], [self.TITLE])
        self.assertEqual(rows[0]["issue"], issue)
        self.assertIsNone(rows[0]["toc_online_at"])
        self.assertIsNone(rows[0]["doi"])

    def test_count_mismatch_missing_boundary_conflicting_header(self):
        for payload in (self.fixture(count=2), self.fixture(boundary=False),
                        self.fixture(second_issue=11)):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    self.parse(payload)

    def test_external_wrong_journal_or_issue_page_links_rejected(self):
        for url in ("https://evil.test" + self.ARTICLE,
                    "/J/JJYJ/Article/Details/abcdefghijklm",
                    "/J/CJYJ/Article/2026/10/CN",
                    "/CN/Y2026/V1/I10/abc"):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    self.parse(self.fixture(row=f'<a href="{url}">{self.TITLE}</a>'))

    def test_duplicate_ids_cannot_fill_declared_count(self):
        row = f'<a href="{self.ARTICLE}">{self.TITLE}</a>'
        with self.assertRaises(ValueError):
            self.parse(self.fixture(count=2, row=row+row))

    def test_priority_prefers_exact_issue_over_larger_mixed_list(self):
        from unittest.mock import patch
        primary = "https://qks.sufe.edu.cn/J/CJYJ/Article/Latest"
        mixed = [{"issue":"2026-10"}, {"issue":"2026-09"}]
        with patch.object(cj, "parse_toc", side_effect=[
            ("2026-10", None, mixed), self.parse(self.fixture())]):
            result = cj.resolve_priority_sources("finance_economics", "财经研究",
                "publisher", primary, "2026-10", lambda _: b"fixture",
                (("publisher", self.URL),))
        self.assertEqual(result[1], self.URL)
        self.assertEqual(len(result[4]), 1)
        self.assertEqual(len(result[5]["source_attempts"]), 2)
