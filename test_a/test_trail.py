"""Offline tests for trail.py and score.py. They need no network.

    python3 -m unittest discover -s test_a
"""
import contextlib
import hashlib
import io
import json
import random
import sqlite3
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
from unittest import mock
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score  # noqa: E402
import trail  # noqa: E402


class Words(unittest.TestCase):
    def test_plural_rule(self):
        pairs = {"topologies": "topology", "networks": "network", "genes": "gene",
                 "process": "process", "virus": "virus", "trees": "tree", "gas": "gas"}
        for word, single in pairs.items():
            self.assertEqual(trail.singular(word), single)

    def test_words(self):
        self.assertEqual(trail.words("The Szederkényi-type NETWORKS, of 2 genes (p53)"),
                         ["szederkenyi", "type", "network", "gene", "p53"])

    def test_stop_words_are_lucenes_33(self):
        self.assertEqual(len(trail.STOP), 33)


class Ranks(unittest.TestCase):
    def test_ties_share_the_average(self):
        self.assertEqual(trail.average_ranks({"a": 5, "b": 3, "c": 3, "d": 1}),
                         {"a": 1, "b": 2.5, "c": 2.5, "d": 4})
        self.assertEqual(trail.average_ranks({"a": 2, "b": 1}, high_first=False),
                         {"a": 2, "b": 1})

    def test_closest_title_counts(self):
        match = trail.TextMatch(["bat echo", "root soil"])
        match.add(1, "Bat echo study", "")
        match.add(2, "Root soil study", "")
        match.add(3, "Bat soil", "nothing else matches in this much longer text")
        match.add(4, "", "")
        rank = match.ranks([1, 2, 3, 4], [1, 2, 3, 4])
        self.assertEqual(rank[1], rank[2])
        self.assertLess(rank[1], rank[3])
        self.assertEqual(rank[4], 4)

    def test_bm25_by_hand(self):
        # Two papers, one query word. The shorter paper must win with equal counts.
        match = trail.TextMatch(["echo"])
        match.add(1, "echo", "one two three four")
        match.add(2, "echo", "one")
        self.assertEqual(match.ranks([1, 2], [1, 2]), {1: 2, 2: 1})


class Split(unittest.TestCase):
    def setUp(self):
        self.order = list(range(1, 401))
        self.text = {p: p for p in self.order}
        kinds = trail.KINDS
        self.branch = {p: (10 * (1 + p % 3), kinds[p % 7 % 3]) for p in self.order}
        self.lists = [[(p, p) for p in range(1, 201)], [(p, p - 200) for p in range(201, 401)]]

    def test_places(self):
        picks = trail.split_choose(self.order, self.text, self.branch, {}, self.lists, 1)
        papers = [p for p, _ in picks]
        slots = [s for _, s in picks]
        self.assertEqual(len(papers), 150)
        self.assertEqual(len(set(papers)), 150)
        self.assertEqual([slots.count(s) for s in ("best", "branch", "deep", "random")],
                         [75, 30, 30, 15])
        self.assertEqual(papers[:75], self.order[:75])
        for p, slot in picks:
            if slot == "deep":
                self.assertTrue(20 < p <= 200 or p > 220)

    def test_branches_take_turns_from_the_least_used(self):
        branch = {1: (1, "similar"), 2: (1, "similar"), 3: (1, "cited"), 4: (2, "similar")}
        got = trail.from_branches({1, 2, 3, 4}, [1, 2, 3, 4], branch,
                                  {(1, "similar"): 5}, 4)
        self.assertEqual(got, [3, 4, 1, 2])

    def test_deep_lists_take_turns(self):
        a = [(p, i) for i, p in enumerate(range(100, 130), 1)]
        b = [(p, i) for i, p in enumerate(range(200, 230), 1)]
        text = {p: -p for p, _ in a + b}
        got = trail.from_deep(set(text), text, [a, b], 4)
        self.assertEqual(got, [129, 229, 128, 228])

    def test_unused_places_are_refilled(self):
        picks = trail.split_choose(self.order, self.text, self.branch, {}, [], 1)
        slots = [s for _, s in picks]
        self.assertEqual(len(picks), 150)
        self.assertEqual(slots.count("best, unused place"), 30)

    def test_random_draw_is_the_same_everywhere(self):
        draw = trail.draw(set(range(1000, 1100)), 1, 5)
        self.assertEqual(draw, trail.draw(set(range(1099, 999, -1)), 1, 5))
        first = min(range(1000, 1100), key=lambda p: hashlib.sha256(
            f"20261223:1:{p}".encode()).hexdigest())
        self.assertEqual(draw[0], first)

    def test_follow(self):
        order = list(range(1, 60))
        picks = trail.split_follow(order, self.text, self.branch, {}, {40, 41, 42})
        self.assertEqual([p for p, _ in picks[:5]], [1, 2, 3, 4, 5])
        self.assertEqual([p for p, s in picks if s == "deep or random"], [40, 41])
        self.assertEqual(len({p for p, _ in picks}), 10)


class World:
    """A small invented literature that answers like the two services."""

    def __init__(self, broken=()):
        rng = random.Random(1)
        topic = ["echo", "bat", "root", "soil", "wing", "larva", "moth", "leaf", "sound", "worm"]
        self.papers = list(range(1, 1501))
        self.text = {p: (" ".join(rng.sample(topic, 4)), " ".join(rng.choices(topic, k=30)))
                     for p in self.papers}
        self.text[7] = ("", "")
        self.links = {(p, k): rng.sample([q for q in self.papers if q != p], 60)
                      for p in self.papers for k in trail.KINDS}
        self.broken, self.calls = set(broken), []

    def __call__(self, service, url, data=None):
        self.calls.append(url)
        parts = urllib.parse.urlsplit(url)
        ask = dict(urllib.parse.parse_qsl(data.decode() if data else parts.query))
        if "efetch" in url:
            rows = "".join(
                f"<PubmedArticle><MedlineCitation><PMID>{p}</PMID><Article><ArticleTitle>"
                f"{escape(self.text[int(p)][0])}</ArticleTitle><Abstract><AbstractText>"
                f"<i>{escape(self.text[int(p)][1])}</i></AbstractText></Abstract></Article>"
                f"</MedlineCitation></PubmedArticle>" for p in ask["id"].split(","))
            return f"<PubmedArticleSet>{rows}</PubmedArticleSet>".encode()
        if "elink" in url:
            p = int(ask["id"])
            if (p, "similar") in self.broken:
                raise trail.Failed("HTTP 500")
            rows = [{"id": str(q), "score": 9000 - i}
                    for i, q in enumerate([p] + self.links[p, "similar"])]
            return json.dumps({"linksets": [{"linksetdbs": [
                {"linkname": "pubmed_pubmed", "links": rows}]}]}).encode()
        p, path = parts.path.split("/")[-2:]
        kind = "cited" if path == "references" else "citing"
        rows = [{"id": str(q), "source": "MED"} for q in self.links[int(p), kind]]
        rows.append({"source": "PPR", "id": "PPR1"})
        outer, inner = (("referenceList", "reference") if kind == "cited"
                        else ("citationList", "citation"))
        short = rows[:-5] if (int(p), kind) in self.broken else rows
        return json.dumps({"hitCount": len(rows), outer: {inner: short}}).encode()


def search(folder, world, starts=(100, 200, 300)):
    return trail.run(list(starts), Path(folder) / "out", Path(folder) / "cache", world,
                     say=lambda *_: None)


def table(log, sql):
    with contextlib.closing(sqlite3.connect(log)) as db:
        return db.execute(sql).fetchall()


class WholeRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.world = World()
        cls.log = search(cls.dir.name, cls.world)

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def test_limits(self):
        for version, status, problems, listed, chosen, followed in table(
                self.log, "SELECT * FROM versions"):
            self.assertEqual((status, chosen, followed), ("complete", 600, 33))
            self.assertGreaterEqual(listed, 600)

    def test_start_papers_are_never_chosen(self):
        self.assertEqual(table(self.log, "SELECT * FROM chosen WHERE paper IN (100,200,300)"), [])

    def test_no_paper_twice(self):
        for name in ("chosen", "followed"):
            self.assertEqual(table(self.log, f"SELECT version, paper FROM {name} "
                                   "GROUP BY 1, 2 HAVING COUNT(*) > 1"), [])

    def test_only_chosen_papers_are_followed(self):
        self.assertEqual(table(self.log, """SELECT * FROM followed f WHERE round > 1 AND
            NOT EXISTS (SELECT 1 FROM chosen c WHERE c.version=f.version AND c.paper=f.paper
            AND c.round < f.round)"""), [])

    def test_versions_see_only_their_own_links(self):
        kinds = dict(table(self.log, "SELECT version, GROUP_CONCAT(DISTINCT kind) "
                           "FROM asked GROUP BY 1"))
        self.assertEqual(kinds[1], "similar")
        self.assertEqual(set(kinds[2].split(",")), {"cited", "citing"})
        self.assertEqual(table(self.log, """SELECT r.version, r.paper FROM ranking r WHERE NOT
            EXISTS (SELECT 1 FROM asked a JOIN lists l ON l.source=a.source AND l.kind=a.kind
            WHERE a.version=r.version AND a.round<=r.round AND l.paper=r.paper)"""), [])

    def test_each_request_is_sent_once(self):
        links = [u for u in self.world.calls if "efetch" not in u]
        self.assertEqual(len(links), len(set(links)))

    def test_self_link_is_dropped_and_places_start_at_one(self):
        self.assertEqual(table(self.log, "SELECT * FROM lists WHERE source=paper"), [])
        self.assertEqual(table(self.log, "SELECT MIN(place) FROM lists"), [(1,)])

    def test_log_holds_no_abstract(self):
        raw = Path(self.log).read_bytes()
        self.assertNotIn(self.world.text[1][1].encode(), raw)

    def test_closed_search_can_not_run_again(self):
        with self.assertRaises(SystemExit):
            search(self.dir.name, self.world)

    def test_same_answers_give_the_same_result(self):
        with tempfile.TemporaryDirectory() as again:
            other = search(again, World())
            for name in ("ranking", "chosen", "followed", "final"):
                self.assertEqual(table(self.log, f"SELECT * FROM {name}"),
                                 table(other, f"SELECT * FROM {name}"))

    def test_scoring(self):
        chosen = [p for (p,) in table(self.log, "SELECT paper FROM chosen WHERE version=3 "
                                      "ORDER BY rowid LIMIT 7")]
        file = Path(self.dir.name) / "answers.json"
        papers = {str(p): {"name": f"paper {p}", "found through": 100} for p in chosen}
        papers["99999"] = {"name": "unreachable", "found through": 100}
        file.write_text(json.dumps({"papers": papers}), encoding="utf-8")
        result, answers = score.score(self.log, file)
        self.assertEqual(result["result"], "PASS")
        self.assertEqual(result["versions"][3]["found"], 7)
        self.assertEqual(result["versions"][3]["papers"]["99999"]["step"], "not reached")
        self.assertIn("unreachable", score.report(result, answers))

    def test_changed_log_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "search.sqlite"
            log.write_bytes(Path(self.log).read_bytes() + b"x")
            log.with_name("search.sha256").write_text(
                Path(self.log).with_name("search.sha256").read_text())
            with self.assertRaises(SystemExit):
                score.score(log, HERE / "answers.json")


class Failures(unittest.TestCase):
    def test_failed_list_makes_only_its_versions_inconclusive(self):
        with tempfile.TemporaryDirectory() as folder:
            log = search(folder, World(broken=[(100, "citing")]))
            status = dict(table(log, "SELECT version, status FROM versions"))
            self.assertEqual(status, {1: "complete", 2: "inconclusive", 3: "inconclusive",
                                      4: "inconclusive"})
            self.assertEqual(table(log, "SELECT status, tries FROM requests "
                                   "WHERE what='citing 100'"), [("failed", 3)])

    def test_busy_service_is_waited_for(self):
        answers = [urllib.error.HTTPError("u", 429, "busy", {"Retry-After": "2"}, None)] * 3
        waits, before = [], trail.busy["waits"]
        with mock.patch("trail.time.sleep", waits.append), \
                mock.patch("trail.urllib.request.urlopen", side_effect=[*answers, io.BytesIO(b"ok")]):
            self.assertEqual(trail.http("PubMed", "http://x.test/"), b"ok")
        self.assertEqual(trail.busy["waits"] - before, 3)
        self.assertTrue({3, 6, 9} <= set(waits))
        broken = urllib.error.HTTPError("u", 500, "broken", {}, None)
        with mock.patch("trail.time.sleep"), \
                mock.patch("trail.urllib.request.urlopen", side_effect=broken):
            with self.assertRaises(trail.Failed):
                trail.http("PubMed", "http://x.test/")

    def test_verdicts(self):
        good = {1: "complete", 2: "complete", 3: "complete", 4: "complete"}
        self.assertEqual(score.verdict({3: 7, 4: 8}, good, [])[0], "PASS")
        self.assertEqual(score.verdict({3: 6, 4: 7}, good, ["passed over"] * 2)[0],
                         "MAIN VERSION FAILED")
        self.assertIn("small model", score.verdict(
            {3: 6, 4: 6}, good, ["passed over", "not reached"])[1])
        self.assertIn("change the links", score.verdict(
            {3: 6, 4: 6}, good, ["not reached", "not reached"])[1])
        self.assertEqual(score.verdict({3: 8, 4: 8}, {**good, 3: "inconclusive"}, [])[0],
                         "INCONCLUSIVE")

    def test_reading_the_services(self):
        with self.assertRaises(trail.Failed):
            trail.read_similar(b'{"error": "x", "linksets": []}', 1)
        self.assertEqual(trail.read_similar(b'{"linksets": [{"dbfrom": "pubmed"}]}', 1)[0], "empty")
        with self.assertRaises(trail.Failed):
            trail.read_citations(b'{"hitCount": 3, "citationList": {"citation": []}}', 1, "citing")
        body = json.dumps({"hitCount": 5000, "citationList": {"citation": [
            {"id": str(i), "source": "MED"} for i in range(1, 1001)]}}).encode()
        self.assertEqual(trail.read_citations(body, 1, "citing")[0], "cut at limit")


class Guards(unittest.TestCase):
    def test_search_never_mentions_the_papers_to_find(self):
        code = (HERE / "trail.py").read_text(encoding="utf-8")
        papers = json.loads((HERE / "answers.json").read_text(encoding="utf-8"))["papers"]
        self.assertEqual(len(papers), 8)
        self.assertEqual([x for x in ["answers.json", *papers] if x in code], [])

    def test_start_papers_need_the_real_command(self):
        old, sys.argv = sys.argv, ["trail.py", "--start", "34035278,1,2", "--out", "x"]
        try:
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                trail.main()
        finally:
            sys.argv = old


if __name__ == "__main__":
    unittest.main()
