"""Repeat of Test A: the same trail, but a model reads every paper and picks.

The rules are in Test-A-Repeat-Plan.md. This program never opens the file with
the papers to find. PubMed access and the request log come from test_a/trail.py.

    python test_a_repeat/search.py --model decider     the main run
    python test_a_repeat/search.py --model pasa        the comparison
"""
import argparse
import contextlib
import hashlib
import json
import math
import platform
import sqlite3
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "test_a"))
sys.path.insert(0, str(HERE))
import trail  # noqa: E402

ROUNDS = 4
FOLLOW = 10             # papers followed in rounds 2 to 4
YES = 0.5               # above this probability, a paper meets a part
AT_ONCE = 200           # readings between two saves
WAITS = 5               # minutes to wait for PubMed when a request has failed three times
MUST_BE_RIGHT = 18      # of the 20 answers in the set-up check
SPEED_PAPERS = 60       # papers read to measure the speed
LIKELY_PAPERS = 3456    # read by Test A's version with the same links
MAX_HOURS = 3.0         # longest reading time that is allowed to start

TABLES = """
CREATE TABLE meta(name TEXT PRIMARY KEY, value TEXT);
CREATE TABLE requests(id INTEGER PRIMARY KEY, service TEXT, what TEXT, status TEXT, tries INT,
  reported INT, kept INT, skipped INT, seconds REAL, sha256 TEXT, note TEXT, at TEXT);
CREATE TABLE lists(source INT, kind TEXT, paper INT, place INT,
  PRIMARY KEY(source, kind, paper)) WITHOUT ROWID;
CREATE TABLE papers(paper INTEGER PRIMARY KEY, title TEXT, year TEXT, has_abstract INT);
CREATE TABLE followed(round INT, turn INT, paper INT, list_status TEXT);
CREATE TABLE answers(paper INT, part INT, probability REAL, PRIMARY KEY(paper, part)) WITHOUT ROWID;
CREATE TABLE ranking(round INT, place INT, paper INT, met INT, total REAL,
  PRIMARY KEY(round, paper)) WITHOUT ROWID;
CREATE TABLE final(place INT, paper INT, met INT, total REAL);
CREATE TABLE outcome(listed INT, read INT, followed INT);
"""


class Texts:
    """Keeps titles and abstracts in memory. trail.Sources fills it."""

    def __init__(self):
        self.of = {}

    def add(self, pmid, title, abstract):
        self.of[pmid] = (title, abstract)


class Stopped(Exception):
    """Something needed is missing or wrong, so the run can't go on."""


# ---------------------------------------------------------------- the model's answers

def checked(answers, jobs):
    if len(answers) != len(jobs):
        raise Stopped(f"The model gave {len(answers)} answers to {len(jobs)} questions.")
    for p in answers:
        if not isinstance(p, float) or not math.isfinite(p) or not 0 <= p <= 1:
            raise Stopped(f"The model gave {p!r} instead of a probability.")
    return answers


class Answers:
    """Asks the model and saves every answer, so an interrupted run can go on."""

    def __init__(self, reader, path, say=print):
        self.reader, self.say = reader, say
        self.new, self.seconds = 0, 0.0
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS answers(key TEXT PRIMARY KEY, probability REAL)")

    def key(self, job):
        whole = json.dumps([self.reader.name, self.reader.revision, *job], ensure_ascii=False)
        return hashlib.sha256(whole.encode()).hexdigest()

    def ask(self, jobs):
        """The probability for each job (request, title, abstract), in the same order."""
        keys = [self.key(job) for job in jobs]
        known = dict(self.db.execute("SELECT key, probability FROM answers"))
        todo = {k: job for k, job in zip(keys, jobs) if k not in known}
        order = sorted(todo, key=lambda k: (sum(map(len, todo[k])), k))    # similar lengths together
        shown = time.monotonic()
        for i in range(0, len(order), AT_ONCE):
            batch = order[i:i + AT_ONCE]
            begin = time.monotonic()
            got = checked(self.reader.read([todo[k] for k in batch]), batch)
            self.seconds += time.monotonic() - begin
            self.new += len(batch)
            self.db.executemany("INSERT OR REPLACE INTO answers VALUES(?,?)", zip(batch, got))
            self.db.commit()
            known.update(zip(batch, got))
            if time.monotonic() - shown > 60:
                shown = time.monotonic()
                self.say(f"  {i + len(batch)} of {len(order)} readings done, "
                         f"{self.new / self.seconds:.1f} a second")
        return [known[k] for k in keys]


# ---------------------------------------------------------------- the search

class Trail:
    def __init__(self, starts, parts, sources, texts, answers, db):
        self.starts, self.parts = starts, parts
        self.sources, self.texts, self.answers, self.db = sources, texts, answers, db
        self.followed = []
        self.listed = {}         # listed paper -> round in which it first came up
        self.met = {}            # read paper -> how many parts it meets
        self.total = {}          # read paper -> its probabilities added up

    def patiently(self, ask, what):
        """Ask PubMed. If that fails, wait a minute and ask again, then stop the run."""
        for turn in range(WAITS + 1):
            if turn:
                time.sleep(60 if self.sources.fetch is trail.http else 0)
            got = ask()
            if got is not None:
                return got
        raise Stopped(f"PubMed didn't send {what}. Nothing is lost: the same command goes on from here.")

    def list_of(self, pmid):
        status, found = self.sources.links(pmid, trail.SIMILAR)
        if status == "failed":
            del self.sources.lists[pmid, trail.SIMILAR]
            return None
        return status, found

    def get_texts(self):
        self.sources.texts(self.listed, self.texts)
        lost, self.sources.lost_text = self.sources.lost_text, set()
        for p in lost:                        # forget the failed ones, so they are asked again
            del self.sources.text[p]
            self.db.execute("DELETE FROM papers WHERE paper=?", (p,))
        return None if lost else True

    def follow(self, papers, round_no):
        for pmid in papers:
            status, found = self.patiently(lambda: self.list_of(pmid),
                                           f"the Similar Articles list of paper {pmid}")
            self.followed.append(pmid)
            self.db.execute("INSERT INTO followed VALUES(?,?,?,?)",
                            (round_no, len(self.followed), pmid, status))
            for p in found:
                if p not in self.starts:
                    self.listed.setdefault(p, round_no)
        self.patiently(self.get_texts, "some titles and abstracts")
        self.db.commit()

    def read(self):
        """Read every new paper once for each part. Papers without any text get no yes."""
        new = sorted(p for p in self.listed if p not in self.met)
        jobs = [(part, *self.texts.of[p]) for p in new if any(self.texts.of[p]) for part in self.parts]
        answers = iter(self.answers.ask(jobs))
        for p in new:
            got = [next(answers) if any(self.texts.of[p]) else 0.0 for _ in self.parts]
            self.met[p] = sum(x > YES for x in got)
            self.total[p] = sum(got)
            self.db.executemany("INSERT INTO answers VALUES(?,?,?)",
                                [(p, i, x) for i, x in enumerate(got, 1)])
        self.db.commit()

    def order(self):
        """Most parts met first, then the higher total, then the lower PubMed ID."""
        return sorted(self.met, key=lambda p: (-self.met[p], -self.total[p], p))

    def rows(self):
        return [(i, p, self.met[p], self.total[p]) for i, p in enumerate(self.order(), 1)]

    def run(self, say=print):
        for round_no in range(1, ROUNDS + 1):
            picks = (self.starts if round_no == 1 else
                     [p for p in self.order() if p not in self.followed][:FOLLOW])
            self.follow(picks, round_no)
            new = sum(p not in self.met for p in self.listed)
            say(f"round {round_no}: {len(picks)} papers followed, {new} new papers to read")
            self.read()
            self.db.executemany("INSERT INTO ranking VALUES(?,?,?,?,?)",
                                [(round_no, *row) for row in self.rows()])
            self.db.commit()
        self.db.executemany("INSERT INTO final VALUES(?,?,?,?)", self.rows())
        self.db.execute("INSERT INTO outcome VALUES(?,?,?)",
                        (len(self.listed), len(self.met), len(self.followed)))
        self.db.commit()


# ---------------------------------------------------------------- the set-up check

def set_up_check(reader, parts, out, cache, fetch=trail.http, say=print):
    """20 easy answers and a speed test on papers about bats. Stops the run if it fails."""
    done = Path(out) / "check.json"
    if done.exists() and json.loads(done.read_text(encoding="utf-8")).get("passed"):
        say("The set-up check was already passed.")
        return
    plan = json.loads((HERE / "check.json").read_text(encoding="utf-8"))
    db = sqlite3.connect(":memory:")
    db.executescript(TABLES)
    sources, texts = trail.Sources(cache, db, fetch), Texts()
    status, similar = sources.links(plan["papers"][0], trail.SIMILAR)
    sources.texts({*plan["papers"], *similar[:SPEED_PAPERS]}, texts)
    db.close()
    if status == "failed" or sources.lost_text or not all(all(texts.of[p]) for p in plan["papers"]):
        raise Stopped("PubMed didn't send the papers for the set-up check. Try again later.")

    jobs = [(plan[kind], *texts.of[p]) for kind in ("fits", "does not fit") for p in plan["papers"]]
    got = checked(reader.read(jobs), jobs)
    n = len(plan["papers"])
    right = sum(p > YES for p in got[:n]) + sum(p <= YES for p in got[n:])

    jobs = [(part, *texts.of[p]) for p in similar[:SPEED_PAPERS] if any(texts.of[p]) for part in parts]
    begin = time.monotonic()
    checked(reader.read(jobs), jobs)
    speed = len(jobs) / max(time.monotonic() - begin, 1e-9)
    hours = LIKELY_PAPERS * len(parts) / speed / 3600
    passed = right >= MUST_BE_RIGHT and hours <= MAX_HOURS
    done.write_text(json.dumps({
        "passed": passed, "right answers": right, "answers": len(got),
        "readings a second": round(speed, 2), "likely reading time in hours": round(hours, 2),
        "fits": got[:n], "does not fit": got[n:]}, indent=1) + "\n", encoding="utf-8")
    say(f"Set-up check: {right} of {len(got)} answers right, {speed:.1f} readings a second. "
        f"Reading should take about {hours * 60:.0f} minutes.")
    if right < MUST_BE_RIGHT:
        raise Stopped(f"The set-up check failed: only {right} of {len(got)} easy answers were right.")
    if hours > MAX_HOURS:
        raise Stopped(f"This machine is too slow: reading would take about {hours:.1f} hours.")


# ---------------------------------------------------------------- the run

def about(reader):
    """What the log says about the model and the machine."""
    facts = {"model": reader.title, "model page": reader.repo, "model version": reader.revision}
    if "torch" in sys.modules:
        import torch
        import transformers
        facts.update({"torch": torch.__version__, "transformers": transformers.__version__})
        if torch.cuda.is_available():
            facts["GPU"] = torch.cuda.get_device_name(0)
    return facts


def run(starts, reader, parts, out, cache, saved, fetch=trail.http, say=print):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    log, seal = out / "search.sqlite", out / "search.sha256"
    log.unlink(missing_ok=True)       # an interrupted run rebuilds its log from the saved answers
    answers = Answers(reader, saved, say)
    with contextlib.closing(sqlite3.connect(log)) as db, contextlib.closing(answers.db):
        db.executescript(TABLES)
        write_log(db, sorted(starts), reader, parts, trail.Sources(cache, db, fetch), answers, say)
    digest = hashlib.sha256(log.read_bytes()).hexdigest()
    seal.write_text(f"{digest}  search.sqlite\n", encoding="utf-8")
    say(f"Search closed. Checksum: {digest}")
    return log


def write_log(db, starts, reader, parts, sources, answers, say):
    facts = {"rules": "Test-A-Repeat-Plan.md", "start papers": json.dumps(starts),
             "started": trail.now(), "commit": trail.commit(),
             "search.py sha256": trail.checksum(__file__),
             "readers.py sha256": trail.checksum(HERE / "readers.py"),
             "card.json sha256": trail.checksum(HERE / "card.json"),
             "python": platform.python_version(), **about(reader)}
    db.executemany("INSERT INTO meta VALUES(?,?)", facts.items())
    Trail(starts, parts, sources, Texts(), answers, db).run(say)
    db.executemany("INSERT INTO meta VALUES(?,?)", [
        ("finished", trail.now()), ("new readings in the last session", str(answers.new)),
        ("reading seconds in the last session", str(round(answers.seconds)))])
    db.commit()
    db.execute("VACUUM")


def main():
    from readers import READERS, OutOfMemory, download
    ask = argparse.ArgumentParser(description="Repeat of Test A. Rules: Test-A-Repeat-Plan.md")
    ask.add_argument("--model", choices=list(READERS), required=True)
    args = ask.parse_args()
    kind = READERS[args.model]
    out, private = ROOT / "results_repeat" / args.model, ROOT / "private"
    if (out / "search.sha256").exists():
        print(f"{kind.title}: this search is already closed. It runs once.")
        return
    out.mkdir(parents=True, exist_ok=True)
    parts = json.loads((HERE / "card.json").read_text(encoding="utf-8"))["parts"]
    try:
        print(f"{kind.title}: downloading the model, unless it's already here.", flush=True)
        folder = download(kind, ROOT / "models" / args.model)
        print(f"{kind.title}: loading it onto the GPU.", flush=True)
        reader = kind(folder)
        set_up_check(reader, parts, out, private / "cache_repeat")
        run(trail.START, reader, parts, out, private / "cache_repeat",
            private / f"answers_{args.model}.sqlite")
    except (Stopped, OutOfMemory) as e:
        sys.exit(f"STOPPED: {e}")


if __name__ == "__main__":
    main()
