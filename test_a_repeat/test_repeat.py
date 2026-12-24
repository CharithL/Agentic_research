"""Tests of the repeat of Test A. They need no network, no GPU and no model.

    python -m unittest discover -s test_a_repeat
"""
import contextlib
import hashlib
import io
import json
import sqlite3
import sys
import tempfile
import types
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import readers  # noqa: E402
import score  # noqa: E402
import search  # noqa: E402

trail = search.trail
CARD = json.loads((HERE / "card.json").read_text(encoding="utf-8"))
quiet = lambda *a: None  # noqa: E731


class World:
    """An invented PubMed. Start papers 1 to 3 lead to a known trail among other papers."""

    # paper -> the papers its Similar Articles list holds, best first
    trail_links = {1: [50], 2: [], 3: [60], 50: [51, 52], 52: [53], 60: [61], 61: [62, 63]}

    def __init__(self, broken=(), no_text=(), drop=()):
        self.broken, self.no_text, self.drop, self.calls = set(broken), set(no_text), set(drop), []

    def list_of(self, p):
        filler = [1000 * p + i for i in range(1, 41)] if p < 1000 else [900000 + p % 100000 + i
                                                                        for i in range(1, 11)]
        known = [q for q in self.trail_links.get(p, []) if (p, q) not in self.drop]
        return filler[:20] + known + filler[20:]

    def __call__(self, service, url, data=None):
        self.calls.append(url)
        ask = dict(urllib.parse.parse_qsl(
            data.decode() if data else urllib.parse.urlsplit(url).query))
        if "efetch" in url:
            rows = []
            for p in map(int, ask["id"].split(",")):
                if p in self.no_text:
                    raise trail.Failed("HTTP 500")
                abstract = "" if p % 10 == 7 and p < 10**6 else f"Abstract of paper {p} & its results <1>."
                rows.append(
                    f"<PubmedArticle><MedlineCitation><PMID>{p}</PMID><Article>"
                    f"<Journal><JournalIssue><PubDate><Year>2020</Year></PubDate></JournalIssue></Journal>"
                    f"<ArticleTitle>{escape(f'Paper {p}')}</ArticleTitle>"
                    + (f"<Abstract><AbstractText>{escape(abstract)}</AbstractText></Abstract>"
                       if abstract else "") + "</Article></MedlineCitation></PubmedArticle>")
            return f"<PubmedArticleSet>{''.join(rows)}</PubmedArticleSet>".encode()
        p = int(ask["id"])
        if p in self.broken:
            raise trail.Failed("HTTP 500")
        found = self.list_of(p)
        return json.dumps({"linksets": [{"linksetdbs": [{"linkname": "pubmed_pubmed", "links": [
            {"id": str(q), "score": str(9000 - i)} for i, q in enumerate(found)]}]}]}).encode()


KNOWN = {50, 51, 52, 53, 60, 61, 62, 63}
ANSWERS = {"papers": {
    "50": {"name": "A", "found through": 1}, "60": {"name": "B", "found through": 3},
    "61": {"name": "C", "found through": 60}, "51": {"name": "D", "found through": 50},
    "52": {"name": "E", "found through": 50}, "62": {"name": "F", "found through": 61},
    "63": {"name": "G", "found through": 61}, "53": {"name": "H", "found through": 52}}}


class Reader:
    """A stand-in for a model. good(paper) says which papers it likes."""

    name, title, repo, revision = "stand-in", "Stand-in", "none", "0"

    def __init__(self, good=lambda p: p in KNOWN, stop_after=None):
        self.good, self.stop_after, self.jobs = good, stop_after, []

    def read(self, jobs):
        if self.stop_after is not None and len(self.jobs) >= self.stop_after:
            raise KeyboardInterrupt
        self.jobs += jobs
        return [0.9 if self.good(int(title.split()[1])) else 0.1 for _, title, _ in jobs]


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        (self.dir / "answers.json").write_text(json.dumps(ANSWERS), encoding="utf-8")

    def search(self, model="decider", reader=None, world=None, parts=("one", "two")):
        reader, world = reader or Reader(), world or World()
        search.run([1, 2, 3], reader, list(parts), self.dir / "results" / model, self.dir / "cache",
                   self.dir / f"answers_{model}.sqlite", fetch=world, say=quiet)
        return reader, world

    def scored(self):
        return score.score(self.dir / "results", self.dir / "answers.json")

    def table(self, sql, model="decider"):
        db = sqlite3.connect(self.dir / "results" / model / "search.sqlite")
        with contextlib.closing(db):
            return db.execute(sql).fetchall()


class Search(Case):
    def test_a_good_reader_finds_the_whole_trail(self):
        self.search()
        self.search("pasa", Reader(good=lambda p: False))
        result, _ = self.scored()
        self.assertEqual(result["result"], "PASS")
        main = result["models"]["decider"]
        self.assertEqual((main["found"], main["in the top 20"], main["status"]), (8, 8, "complete"))
        self.assertEqual(main["papers"]["53"]["first came up"], {"round": 3, "through": 52, "place": 21})

    def test_rounds_and_follows(self):
        self.search()
        turns = self.table("SELECT round, COUNT(*) FROM followed GROUP BY round")
        self.assertEqual(turns, [(1, 3), (2, 10), (3, 10), (4, 10)])
        self.assertEqual(self.table("SELECT paper FROM followed WHERE round=1"), [(1,), (2,), (3,)])
        self.assertEqual(self.table("SELECT COUNT(*), COUNT(DISTINCT paper) FROM followed"), [(33, 33)])

    def test_every_listed_paper_is_read_once_for_each_part(self):
        reader, _ = self.search(parts=("one", "two", "three"))
        listed = self.table("SELECT COUNT(DISTINCT paper) FROM lists WHERE paper > 3")[0][0]
        self.assertEqual(len(reader.jobs), 3 * listed)
        self.assertEqual(len(set(reader.jobs)), len(reader.jobs))
        self.assertEqual(self.table("SELECT COUNT(*) FROM answers"), [(3 * listed,)])
        self.assertFalse(any(title in ("Paper 1", "Paper 2", "Paper 3") for _, title, _ in reader.jobs))

    def test_order_is_parts_then_total_then_lower_id(self):
        t = search.Trail([], ["a", "b"], None, None, None, None)
        t.met = {5: 1, 4: 1, 3: 2, 2: 0, 1: 0}
        t.total = {5: 0.7, 4: 0.7, 3: 1.1, 2: 0.9, 1: 0.2}
        self.assertEqual(t.order(), [3, 4, 5, 2, 1])

    def test_no_abstract_means_the_title_alone(self):
        reader, _ = self.search()
        without = [job for job in reader.jobs if job[1].endswith("7")]
        self.assertTrue(without)
        self.assertTrue(all(abstract == "" for _, _, abstract in without))
        with_one = next(a for _, title, a in reader.jobs if title == "Paper 1001")
        self.assertEqual(with_one, "Abstract of paper 1001 & its results <1>.")

    def test_same_result_twice(self):
        self.search("one")
        self.search("two")
        sql = "SELECT * FROM final ORDER BY place"
        self.assertEqual(self.table(sql, "one"), self.table(sql, "two"))

    def test_an_interrupted_run_goes_on(self):
        with self.assertRaises(KeyboardInterrupt):
            self.search(reader=Reader(stop_after=600))
        self.assertFalse((self.dir / "results/decider/search.sha256").exists())
        rest, world = self.search()
        self.search("whole", Reader())
        self.assertLess(len(rest.jobs), self.table("SELECT COUNT(*) FROM answers", "whole")[0][0])
        sql = "SELECT * FROM final ORDER BY place"
        self.assertEqual(self.table(sql), self.table(sql, "whole"))

    def test_both_models_see_the_same_lists(self):
        _, first = self.search(reader=Reader(good=lambda p: False))
        _, second = self.search("pasa", reader=Reader(good=lambda p: False))
        self.assertTrue(first.calls)
        self.assertEqual(second.calls, [])

    def stops_and_goes_on(self, world, what):
        with self.assertRaisesRegex(search.Stopped, what):
            self.search(world=world)
        self.assertFalse((self.dir / "results/decider/search.sha256").exists())
        with contextlib.closing(sqlite3.connect(self.dir / "answers_decider.sqlite")) as db:
            before = db.execute("SELECT COUNT(*) FROM answers").fetchone()[0]
        rest, _ = self.search()               # PubMed works again
        self.search("whole")
        sql = "SELECT * FROM final ORDER BY place"
        self.assertEqual(self.table(sql), self.table(sql, "whole"))
        self.assertEqual([(before + len(rest.jobs),)], self.table("SELECT COUNT(*) FROM answers"))
        self.assertEqual(self.scored()[0]["result"], "PASS")

    def test_a_failed_list_stops_the_run_and_it_can_go_on(self):
        world = World(broken={50})
        self.stops_and_goes_on(world, "the Similar Articles list of paper 50")
        self.assertEqual(sum("&id=50&" in url for url in world.calls), trail.TRIES * (search.WAITS + 1))

    def test_failed_texts_stop_the_run_and_it_can_go_on(self):
        self.stops_and_goes_on(World(no_text={50001}), "some titles and abstracts")

    def test_a_short_failure_only_costs_time(self):
        class Shaky(World):
            """The first 4 requests for the list of paper 50 and for some texts fail."""
            left = {"list": 4, "text": 4}

            def __call__(self, service, url, data=None):
                kind = "text" if data and b"50001" in data else "list" if "&id=50&" in url else ""
                if kind and self.left[kind]:
                    self.left[kind] -= 1
                    raise trail.Failed("HTTP 500")
                return super().__call__(service, url, data)
        world = Shaky()
        self.search(world=world)
        self.assertEqual(world.left, {"list": 0, "text": 0})
        self.search("whole")
        sql = "SELECT * FROM final ORDER BY place"
        self.assertEqual(self.table(sql), self.table(sql, "whole"))
        self.assertEqual(self.table("SELECT COUNT(*) FROM papers"), self.table("SELECT COUNT(*) FROM papers", "whole"))

    def test_bad_answers_stop_the_run(self):
        for bad in ([float("nan")], [1.5], ["True"], []):
            with self.assertRaises(search.Stopped):
                search.checked(bad, ["job"])

    def test_the_search_never_opens_the_answers(self):
        source = (HERE / "search.py").read_text(encoding="utf-8")
        self.assertNotIn("answers.json", source)


class Scoring(Case):
    def test_picked_wrongly(self):
        self.search(reader=Reader(good=lambda p: p >= 1000))
        result, _ = self.scored()
        self.assertEqual(result["result"], "FAIL")
        self.assertIn("read but not picked", result["next step"])
        papers = result["models"]["decider"]["papers"]
        self.assertEqual(papers["62"]["step"], "a paper leading to it was read but not followed")
        self.assertEqual(papers["62"]["lost at"], 60)

    def test_not_reached(self):
        self.search(world=World(drop={(1, 50), (3, 60)}))
        result, _ = self.scored()
        self.assertIn("add citations", result["next step"])
        papers = result["models"]["decider"]["papers"]
        self.assertEqual({p["step"] for p in papers.values()}, {"never came up"})
        self.assertEqual((papers["53"]["lost at"], papers["50"]["lost at"]), (50, 50))

    def test_ranked_too_low(self):
        with mock.patch.object(score, "WITHIN", 5):
            self.search()
            result, _ = self.scored()
        self.assertEqual(result["models"]["decider"]["found"], 5)
        self.assertEqual(result["result"], "FAIL")

    def test_the_comparison_can_only_be_second_choice(self):
        self.search(reader=Reader(good=lambda p: p >= 1000))
        self.search("pasa")
        result, _ = self.scored()
        self.assertEqual(result["result"], "FAIL")
        self.assertIn("second choice", result["next step"])

    def test_main_result_counts_without_the_comparison(self):
        self.search()
        result, answers = self.scored()
        self.assertEqual(result["result"], "PASS")
        text = score.report(result, answers)
        self.assertIn("The search didn't finish.", text)
        self.assertIn("| Perplexity Decider v1.3 (main) | 8 of 8 | 8 | 8 |", text)

    def test_answers_stay_closed_until_a_search_is_closed(self):
        with self.assertRaises(SystemExit):
            score.score(self.dir / "results", self.dir / "no such file.json")

    def test_a_changed_log_is_refused(self):
        self.search()
        db = sqlite3.connect(self.dir / "results/decider/search.sqlite")
        db.execute("UPDATE final SET place=1 WHERE paper=53")
        db.commit()
        db.close()
        result, _ = self.scored()
        self.assertEqual(result["result"], "NO RESULT")
        self.assertIn("changed after it was closed", result["models"]["decider"]["problems"])

    def test_counts(self):
        self.search(reader=Reader())
        main = self.scored()[0]["models"]["decider"]
        self.assertEqual(main["yes for each part"], [8, 8])
        self.assertEqual(main["unsure papers"], 0)
        self.assertGreater(main["without abstract"], 0)
        self.assertEqual(len(main["best 20"]), 20)

    def test_real_answers_file_has_known_paths(self):
        answers = json.loads((search.ROOT / "test_a/answers.json").read_text(encoding="utf-8"))["papers"]
        self.assertEqual(len(answers), 8)
        for paper in answers:
            up, steps = paper, 0
            while str(up) in answers:
                up, steps = answers[str(up)]["found through"], steps + 1
            self.assertIn(up, trail.START)
            self.assertLessEqual(steps, 3)


class Check(Case):
    bats = json.loads((HERE / "check.json").read_text(encoding="utf-8"))

    def check(self, reader):
        out = self.dir / "out"
        out.mkdir(exist_ok=True)
        # The real list of the first paper holds some of the other check papers too.
        others = self.bats["papers"][1:4]
        with mock.patch.object(World, "list_of", lambda self, p: others + [p + i for i in range(1, 81)]):
            search.set_up_check(reader, CARD["parts"], out, self.dir / "cache", World(), quiet)
        return json.loads((out / "check.json").read_text(encoding="utf-8"))

    def test_a_working_reader_passes_and_is_not_asked_again(self):
        class Good(Reader):
            def read(self, jobs):
                self.jobs += jobs
                return [0.9 if "bats" in request else 0.1 for request, _, _ in jobs]
        reader = Good()
        self.assertEqual(self.check(reader)["right answers"], 20)
        asked = len(reader.jobs)
        self.assertEqual(asked, 20 + 60 * 5)
        self.check(reader)
        self.assertEqual(len(reader.jobs), asked)

    def test_a_reader_that_always_says_yes_is_stopped(self):
        with self.assertRaisesRegex(search.Stopped, "only 10 of 20"):
            self.check(Reader(good=lambda p: True))

    def test_a_slow_machine_is_stopped(self):
        clock = iter(range(0, 10**9, 1000))
        reader = Reader()
        reader.read = lambda jobs: [0.9 if "bats" in r else 0.1 for r, _, _ in jobs]
        real = search.time
        fake = types.SimpleNamespace(monotonic=lambda: next(clock), sleep=real.sleep,
                                     strftime=real.strftime, gmtime=real.gmtime)
        with mock.patch.object(search, "time", fake), self.assertRaisesRegex(search.Stopped, "too slow"):
            self.check(reader)

    def test_check_papers_are_not_part_of_the_test(self):
        answers = json.loads((search.ROOT / "test_a/answers.json").read_text(encoding="utf-8"))["papers"]
        self.assertEqual(len(set(self.bats["papers"])), 10)
        self.assertFalse(set(self.bats["papers"]) & {*map(int, answers), *trail.START})


class Readers(unittest.TestCase):
    def test_card(self):
        self.assertTrue(3 <= len(CARD["parts"]) <= 5)
        for part in CARD["parts"]:
            self.assertTrue(part.startswith("Give me papers that "))

    def test_decider_request(self):
        reader = readers.Decider.__new__(readers.Decider)
        got = reader.request("Give me papers that X.", "T", "A")
        self.assertEqual(got["state"], {"user_query": "Give me papers that X.",
                                        "paper": {"title": "T", "abstract": "A"}})
        self.assertEqual(got["questions"]["fits"]["type"], "noul")
        self.assertNotIn("abstract", reader.request("Q", "T", "")["state"]["paper"])

    def test_decider_answers_keep_their_order(self):
        class Loader:
            batch_tokens = 32768

            def decide(self, requests):
                return [{"answers": {"fits": {"type": "noul", "noul": float(r["state"]["paper"]["title"])}}}
                        for r in requests]
        fake = types.SimpleNamespace(cuda=types.SimpleNamespace(
            OutOfMemoryError=MemoryError, empty_cache=lambda: None))
        reader = readers.Decider.__new__(readers.Decider)
        reader.model = Loader()
        with mock.patch.dict(sys.modules, torch=fake):
            self.assertEqual(reader.read([("q", "0.25", ""), ("q", "0.75", "a")]), [0.25, 0.75])

    def test_full_gpu_halves_the_batches(self):
        fake = types.SimpleNamespace(cuda=types.SimpleNamespace(
            OutOfMemoryError=MemoryError, empty_cache=lambda: None))
        size = [32768]

        def attempt(limit):
            if size[0] > limit:
                raise MemoryError
            return "done"
        with mock.patch.dict(sys.modules, torch=fake), contextlib.redirect_stdout(io.StringIO()):
            put = lambda n: size.__setitem__(0, n)  # noqa: E731
            self.assertEqual(readers.smaller_batches(lambda: attempt(9000), lambda: size[0], put), "done")
            self.assertEqual(size, [8192])
            with self.assertRaises(readers.OutOfMemory):
                readers.smaller_batches(lambda: attempt(1), lambda: size[0], put)

    def test_pasa_prompt_is_the_published_one(self):
        digest = hashlib.sha256(readers.Pasa.prompt.encode()).hexdigest()
        self.assertEqual(digest, "edcad18c973d7da162ca7a810f5fd381af2373bb8f56acbff53ca5cb0afbe1f7")
        text = readers.Pasa.request(readers.Pasa, "Q {x}", "T {y}", "A")
        self.assertTrue(text.startswith("You are an elite researcher in the field of AI, conducting research on Q {x}."))
        self.assertTrue(text.endswith("User Query: Q {x}\n\nOutput format: Decision: True/False\nReason:... \nDecision:"))


if __name__ == "__main__":
    unittest.main()
