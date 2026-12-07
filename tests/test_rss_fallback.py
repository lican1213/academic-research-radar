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
