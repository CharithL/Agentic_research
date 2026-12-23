"""Test A search: follow paper links from three start papers, with no AI model.

The rules are in Test-A-Plan.md. This program never opens the file with the
papers to find. It needs Python 3.9 or later and nothing else.

    python3 test_a/trail.py --check-access     can this computer reach the services?
    python3 test_a/trail.py --run-test-a       the real test, once
    python3 test_a/trail.py --start 1,2,3 --out some_folder     a check on other papers
"""
import argparse
import hashlib
import json
import math
import os
import platform
import re
import sqlite3
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = "0.3"

# Start papers, lowest PubMed ID first: Shen, Pando, CellOracle.
START = [34035278, 36198796, 36755098]

SIMILAR, CITED, CITING = "similar", "cited", "citing"
KINDS = [SIMILAR, CITED, CITING]
VERSIONS = {1: [SIMILAR], 2: [CITED, CITING], 3: KINDS, 4: KINDS}

ROUNDS = 4
CHOOSE = 150                      # papers chosen in a round
FOLLOW = 10                       # papers followed in rounds 2 to 4
SPLIT_CHOOSE = (75, 30, 30, 15)   # version 4: best, less-used branches, deep, random
SPLIT_FOLLOW = (5, 3, 2)          # version 4: best, less-used branches, deep or random
DEEP = 20                         # "deep" starts below this place
OFFSET = 60                       # score = 1/(60 + text rank) + 1/(60 + link rank)
K1, B = 1.2, 0.75                 # Lucene's BM25 defaults
LIST_LIMIT = 1000                 # entries kept from one list
SEED = 20261223
TEXT_BATCH = 200                  # abstracts in one request
TRIES = 3                         # one try and two repeats
BUSY_WAITS = 10                   # waits when a service says "too many requests"

# Lucene's default English stop words.
STOP = set(
    "a an and are as at be but by for if in into is it no not of on or such that the "
    "their then there these they this to was will with".split()
)

NCBI = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/MED/"
PAUSE = {"PubMed": 0.4, "Europe PMC": 0.2}      # seconds between requests
AGENT = "charith-himari-test-a/0.3 (+https://github.com/CharithL/Agentic_research)"


# ---------------------------------------------------------------- words and ranks

def singular(word):
    """Harman's S rule for words longer than three characters."""
    if len(word) <= 3:
        return word
    if word.endswith("ies") and not word.endswith(("eies", "aies")):
        return word[:-3] + "y"
    if word.endswith("es") and not word.endswith(("aes", "ees", "oes")):
        return word[:-1]
    if word.endswith("s") and not word.endswith(("us", "ss")):
        return word[:-1]
    return word


def words(text):
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return [singular(w) for w in re.findall(r"[^\W_]+", text) if len(w) > 1 and w not in STOP]


def average_ranks(value, high_first=True):
    """Rank the keys of a dict from 1. Tied keys share their average rank."""
    order = sorted(value, key=lambda k: -value[k] if high_first else value[k])
    ranks, i = {}, 0
    while i < len(order):
        j = i
        while j < len(order) and value[order[j]] == value[order[i]]:
            j += 1
        for key in order[i:j]:
            ranks[key] = (i + 1 + j) / 2
        i = j
    return ranks


class TextMatch:
    """BM25 match of titles and abstracts with the closest start title."""

    def __init__(self, titles):
        self.queries = [sorted(set(words(t))) for t in titles]
        self.terms = set().union(*map(set, self.queries))
        self.length, self.count = {}, {}

    def add(self, pmid, title, abstract):
        tokens = words(f"{title} {abstract}")
        self.length[pmid] = len(tokens)
        count = {}
        for t in tokens:
            if t in self.terms:
                count[t] = count.get(t, 0) + 1
        self.count[pmid] = count

    def ranks(self, group, listed):
        """Text ranks inside group. Word statistics come from all listed papers."""
        with_text = [p for p in listed if self.length.get(p)]
        n = len(with_text)
        mean = sum(self.length[p] for p in with_text) / n if n else 1.0
        df = dict.fromkeys(self.terms, 0)
        for p in with_text:
            for t in self.count[p]:
                df[t] += 1
        idf = {t: math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5)) for t in self.terms}
        best = {}
        for query in self.queries:
            value = {}
            for p in group:
                if not self.length.get(p):
                    value[p] = -1.0             # no text: behind every paper that has some
                    continue
                norm = K1 * (1 - B + B * self.length[p] / mean)
                total = 0.0
                for t in query:
                    tf = self.count[p].get(t, 0)
                    if tf:
                        total += idf[t] * tf * (K1 + 1) / (tf + norm)
                value[p] = total
            for p, rank in average_ranks(value).items():
                best[p] = min(rank, best.get(p, rank))
        return average_ranks(best, high_first=False)


# ---------------------------------------------------------------- version 4's split

def branch_key(branch):
    return branch[0], KINDS.index(branch[1])


def from_branches(left, order, branch, use, places):
    """Give each place to the branch used least so far, and there to the best score."""
    queue = {}
    for p in order:
        if p in left:
            queue.setdefault(branch[p], []).append(p)
    for q in queue.values():
        q.reverse()
    picked = []
    while len(picked) < places and queue:
        b = min(queue, key=lambda x: (use.get(x, 0), branch_key(x)))
        picked.append(queue[b].pop())
        use[b] = use.get(b, 0) + 1
        if not queue[b]:
            del queue[b]
    return picked


def from_deep(left, text_rank, similar_lists, places):
    """The Similar Articles lists take turns with their best text rank below place 20."""
    queues = []
    for entries in similar_lists:
        deep = [p for p, place in entries if place > DEEP and p in left]
        queues.append(sorted(deep, key=lambda p: (text_rank[p], p), reverse=True))
    picked, taken = [], set()
    while len(picked) < places and any(queues):
        for q in queues:
            while q and q[-1] in taken:
                q.pop()
            if q and len(picked) < places:
                p = q.pop()
                taken.add(p)
                picked.append(p)
    return picked


def draw(left, round_no, places):
    """The same random draw on every computer: smallest SHA-256 of seed, round and ID."""
    def key(p):
        return hashlib.sha256(f"{SEED}:{round_no}:{p}".encode()).hexdigest()
    return sorted(left, key=key)[:places]


def split_choose(order, text_rank, branch, use, similar_lists, round_no,
                 sizes=SPLIT_CHOOSE, total=CHOOSE):
    left, out = set(order), []

    def take(papers, slot, count=True):
        for p in papers:
            left.discard(p)
            out.append((p, slot))
            if count:
                use[branch[p]] = use.get(branch[p], 0) + 1

    take(order[:sizes[0]], "best")
    take(from_branches(left, order, branch, use, sizes[1]), "branch", count=False)
    take(from_deep(left, text_rank, similar_lists, sizes[2]), "deep")
    take(draw(left, round_no, sizes[3]), "random")
    take([p for p in order if p in left][:total - len(out)], "best, unused place")
    return out


def split_follow(order, text_rank, branch, use, low, sizes=SPLIT_FOLLOW, total=FOLLOW):
    left, out = set(order), []

    def take(papers, slot, count=True):
        for p in papers:
            left.discard(p)
            out.append((p, slot))
            if count:
                use[branch[p]] = use.get(branch[p], 0) + 1

    take(order[:sizes[0]], "best")
    take(from_branches(left, order, branch, use, sizes[1]), "branch", count=False)
    take(sorted((p for p in left if p in low), key=lambda p: (text_rank[p], p))[:sizes[2]],
         "deep or random")
    take([p for p in order if p in left][:total - len(out)], "best, unused place")
    return out


# ---------------------------------------------------------------- the two services

class Failed(Exception):
    pass


last_request = {}
busy = {"waits": 0}


def http(service, url, data=None):
    """One paced request. Waits when the service is busy. Returns the body or raises Failed."""
    request = urllib.request.Request(url, data=data, headers={"User-Agent": AGENT})
    for turn in range(1, BUSY_WAITS + 2):
        wait = last_request.get(service, 0) + PAUSE[service] - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            with urllib.request.urlopen(request, timeout=90) as reply:
                return reply.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or turn > BUSY_WAITS:
                raise Failed(f"HTTP {e.code}") from e
            later = (e.headers.get("Retry-After") or "") if e.headers else ""
            busy["waits"] += 1
            time.sleep(min(max(int(later) if later.isdigit() else 0, 3 * turn), 60))
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            raise Failed(f"{type(e).__name__}: {getattr(e, 'reason', e)}"[:200]) from e
        finally:
            last_request[service] = time.monotonic()


def ncbi_url(tool, **params):
    params["tool"] = "charith_himari_test_a"
    if os.environ.get("NCBI_EMAIL"):
        params["email"] = os.environ["NCBI_EMAIL"]
    return NCBI + tool + ".fcgi", params


def read_similar(body, pmid):
    data = json.loads(body)
    sets = data.get("linksets")
    if not sets or any(k.lower() == "error" for k in data):
        raise Failed("PubMed sent no link set")
    found = []
    for db in sets[0].get("linksetdbs") or []:
        if db.get("linkname") == "pubmed_pubmed":
            best_first = sorted(db.get("links", []), key=lambda x: -int(x["score"]))
            found = [int(x["id"]) for x in best_first]
    found = [p for p in dict.fromkeys(found) if p != pmid]
    status = "empty" if not found else "cut at limit" if len(found) > LIST_LIMIT else "complete"
    return status, found[:LIST_LIMIT], len(found), 0


def read_citations(body, pmid, kind):
    data = json.loads(body)
    if "hitCount" not in data:
        raise Failed("Europe PMC sent no count")
    outer, inner = (("referenceList", "reference") if kind == CITED
                    else ("citationList", "citation"))
    rows = (data.get(outer) or {}).get(inner) or []
    reported = int(data["hitCount"])
    if len(rows) < min(reported, LIST_LIMIT):
        raise Failed(f"shorter than expected: {len(rows)} of {reported}")
    found, skipped = [], 0
    for row in rows:
        if row.get("source") == "MED" and str(row.get("id", "")).isdigit():
            found.append(int(row["id"]))
        else:
            skipped += 1
    found = [p for p in dict.fromkeys(found) if p != pmid]
    status = ("empty" if reported == 0 else
              "cut at limit" if reported > LIST_LIMIT else "complete")
    return status, found, reported, skipped


def read_texts(body, asked):
    texts = {}
    root = ET.fromstring(body)
    if root.tag != "PubmedArticleSet":
        raise Failed(f"PubMed sent {root.tag}")

    def flat(node):
        return " ".join("".join(node.itertext()).split()) if node is not None else ""

    for record in root:
        pmid = record.findtext(".//PMID")
        if not pmid:
            continue
        title = flat(record.find(".//ArticleTitle")) or flat(record.find(".//BookTitle"))
        parts = record.findall("./MedlineCitation/Article/Abstract/AbstractText")
        parts = parts or record.findall("./BookDocument/Abstract/AbstractText")
        year = (record.findtext(".//JournalIssue/PubDate/Year")
                or (record.findtext(".//JournalIssue/PubDate/MedlineDate") or "")[:4])
        texts[int(pmid)] = (title, " ".join(flat(p) for p in parts).strip(), year)
    missing = sum(1 for p in asked if p not in texts)
    if missing > max(5, len(asked) // 10):
        raise Failed(f"shorter than expected: {missing} of {len(asked)} texts missing")
    return "complete", texts, len(asked), missing


class Sources:
    """Asks the services, saves each answer once and writes every request to the log."""

    def __init__(self, cache, db, fetch=http):
        self.cache, self.db, self.fetch = Path(cache), db, fetch
        self.cache.mkdir(parents=True, exist_ok=True)
        self.lists, self.text, self.lost_text = {}, {}, set()

    def request(self, service, what, url, params, read, post=False):
        query = urllib.parse.urlencode(params)
        name = hashlib.sha256(f"{url}?{query}".encode()).hexdigest()[:32]
        saved = self.cache / name
        started, waits = time.monotonic(), busy["waits"]
        if saved.exists():
            body = saved.read_bytes()
            result, tries, note = read(body), 0, "saved answer"
        else:
            result, note = None, ""
            for tries in range(1, TRIES + 1):
                try:
                    body = (self.fetch(service, url, query.encode()) if post
                            else self.fetch(service, f"{url}?{query}"))
                    result = read(body)
                    part = saved.with_suffix(".part")
                    part.write_bytes(body)
                    part.replace(saved)
                    break
                except (Failed, ValueError, KeyError, TypeError, ET.ParseError) as e:
                    note = f"{type(e).__name__}: {e}"[:300]
                    if tries < TRIES:
                        time.sleep(0 if self.fetch is not http else 3 ** tries)
        status, kept, reported, skipped = result if result else ("failed", (), None, None)
        if busy["waits"] > waits:
            note = f"{note} waited {busy['waits'] - waits} times for a busy service".strip()
        self.db.execute(
            "INSERT INTO requests(service,what,status,tries,reported,kept,skipped,seconds,"
            "sha256,note,at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (service, what, status, tries, reported, len(kept), skipped,
             round(time.monotonic() - started, 2),
             hashlib.sha256(body).hexdigest() if result else None, note, now()))
        self.db.commit()
        return result

    def links(self, pmid, kind):
        """Returns (status, papers in list order)."""
        if (pmid, kind) in self.lists:
            return self.lists[pmid, kind]
        if kind == SIMILAR:
            url, params = ncbi_url("elink", dbfrom="pubmed", db="pubmed", id=pmid,
                                   cmd="neighbor_score", linkname="pubmed_pubmed",
                                   retmode="json")
            got = self.request("PubMed", f"{kind} {pmid}", url, params,
                               lambda body: read_similar(body, pmid))
        else:
            path = "references" if kind == CITED else "citations"
            got = self.request("Europe PMC", f"{kind} {pmid}", f"{EPMC}{pmid}/{path}",
                               {"page": 1, "pageSize": LIST_LIMIT, "format": "json"},
                               lambda body: read_citations(body, pmid, kind))
        answer = (got[0], got[1]) if got else ("failed", [])
        self.lists[pmid, kind] = answer
        self.db.executemany(
            "INSERT INTO lists VALUES(?,?,?,?)",
            [(pmid, kind, p, i) for i, p in enumerate(answer[1], 1)])
        self.db.commit()
        return answer

    def texts(self, pmids, match):
        """Get titles and abstracts. Only the titles go into the log."""
        need = sorted(p for p in pmids if p not in self.text)
        for i in range(0, len(need), TEXT_BATCH):
            batch = need[i:i + TEXT_BATCH]
            url, params = ncbi_url("efetch", db="pubmed", retmode="xml",
                                   id=",".join(map(str, batch)))
            got = self.request("PubMed", f"texts {batch[0]}-{batch[-1]} ({len(batch)})",
                               url, params, lambda body: read_texts(body, batch), post=True)
            if not got:
                self.lost_text.update(batch)
            texts = got[1] if got else {}
            for p in batch:
                title, abstract, year = texts.get(p, ("", "", ""))
                self.text[p] = title
                match.add(p, title, abstract)
                self.db.execute("INSERT INTO papers VALUES(?,?,?,?)",
                                (p, title, year, int(bool(abstract))))
            self.db.commit()


# ---------------------------------------------------------------- one version

class Trail:
    def __init__(self, version, starts, sources, match, db):
        self.version, self.kinds = version, VERSIONS[version]
        self.starts, self.sources, self.match, self.db = starts, sources, match, db
        self.followed = []        # in the order they were followed
        self.home = {}            # followed paper -> start paper it descends from
        self.linkers = {}         # listed paper -> followed papers that link to it
        self.branch = {}          # listed paper -> (start paper, kind) that listed it first
        self.similar_lists = []   # (paper, place) lists of the followed papers
        self.chosen = {}          # paper -> kind of place it took
        self.chosen_use, self.followed_use = {}, {}
        self.problems = []

    def follow(self, picks, round_no):
        for pmid, slot in picks:
            self.followed.append(pmid)
            self.home[pmid] = pmid if pmid in self.starts else self.branch[pmid][0]
            self.db.execute("INSERT INTO followed VALUES(?,?,?,?,?)",
                            (self.version, round_no, len(self.followed), pmid, slot))
            for kind in self.kinds:
                status, found = self.sources.links(pmid, kind)
                self.db.execute("INSERT INTO asked VALUES(?,?,?,?,?)",
                                (self.version, round_no, pmid, kind, status))
                if status == "failed":
                    self.problems.append(f"{kind} list of {pmid} failed")
                if kind == SIMILAR:
                    self.similar_lists.append([(p, i) for i, p in enumerate(found, 1)])
                for p in found:
                    if p in self.starts:
                        continue
                    self.linkers.setdefault(p, set()).add(pmid)
                    self.branch.setdefault(p, (self.home[pmid], kind))
        self.sources.texts(self.linkers, self.match)
        lost = self.sources.lost_text.intersection(self.linkers)
        if lost:
            self.problems.append(f"no text for {len(lost)} papers after a failed request")

    def rank(self, group):
        text = self.match.ranks(group, self.linkers)
        link = average_ranks({p: len(self.linkers[p]) for p in group})
        score = {p: 1 / (OFFSET + text[p]) + 1 / (OFFSET + link[p]) for p in group}
        order = sorted(group, key=lambda p: (-score[p], p))
        return order, text, link, score

    def choose(self, round_no):
        group = [p for p in self.linkers if p not in self.chosen]
        order, text, link, score = self.rank(group)
        self.db.executemany(
            "INSERT INTO ranking VALUES(?,?,?,?,?,?)",
            [(self.version, round_no, p, i, text[p], link[p]) for i, p in enumerate(order, 1)])
        if self.version == 4:
            picks = split_choose(order, text, self.branch, self.chosen_use,
                                 self.similar_lists, round_no)
        else:
            picks = [(p, "best") for p in order[:CHOOSE]]
        for p, slot in picks:
            self.chosen[p] = slot
            self.db.execute("INSERT INTO chosen VALUES(?,?,?,?)",
                            (self.version, round_no, p, slot))

    def next_to_follow(self):
        group = [p for p in self.chosen if p not in self.home]
        order, text, _, _ = self.rank(group)
        if self.version != 4:
            return [(p, "best") for p in order[:FOLLOW]]
        low = {p for p, slot in self.chosen.items() if slot in ("deep", "random")}
        return split_follow(order, text, self.branch, self.followed_use, low)

    def run(self, say=print):
        for round_no in range(1, ROUNDS + 1):
            picks = ([(p, "start") for p in self.starts] if round_no == 1
                     else self.next_to_follow())
            self.follow(picks, round_no)
            self.choose(round_no)
            self.db.commit()
            say(f"version {self.version}, round {round_no}: followed {len(self.followed)}, "
                f"listed {len(self.linkers)}, chosen {len(self.chosen)}")
        order = self.rank(list(self.chosen))[0]
        self.db.executemany("INSERT INTO final VALUES(?,?,?)",
                            [(self.version, i, p) for i, p in enumerate(order, 1)])
        self.db.execute(
            "INSERT INTO versions VALUES(?,?,?,?,?,?)",
            (self.version, "inconclusive" if self.problems else "complete",
             "; ".join(self.problems), len(self.linkers), len(self.chosen), len(self.followed)))
        self.db.commit()


# ---------------------------------------------------------------- the run

TABLES = """
CREATE TABLE meta(name TEXT PRIMARY KEY, value TEXT);
CREATE TABLE requests(id INTEGER PRIMARY KEY, service TEXT, what TEXT, status TEXT, tries INT,
  reported INT, kept INT, skipped INT, seconds REAL, sha256 TEXT, note TEXT, at TEXT);
CREATE TABLE lists(source INT, kind TEXT, paper INT, place INT,
  PRIMARY KEY(source, kind, paper)) WITHOUT ROWID;
CREATE TABLE papers(paper INTEGER PRIMARY KEY, title TEXT, year TEXT, has_abstract INT);
CREATE TABLE asked(version INT, round INT, source INT, kind TEXT, status TEXT);
CREATE TABLE followed(version INT, round INT, turn INT, paper INT, slot TEXT);
CREATE TABLE ranking(version INT, round INT, paper INT, place INT, text_rank REAL,
  link_rank REAL, PRIMARY KEY(version, round, paper)) WITHOUT ROWID;
CREATE TABLE chosen(version INT, round INT, paper INT, slot TEXT);
CREATE TABLE final(version INT, place INT, paper INT);
CREATE TABLE versions(version INT PRIMARY KEY, status TEXT, problems TEXT, listed INT,
  chosen INT, followed INT);
"""


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def checksum(path):
    """SHA-256 of a text file, with the same result for Windows and Linux line ends."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def commit():
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                             capture_output=True, text=True, timeout=10)
        dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain",
                                "--untracked-files=no"],
                               capture_output=True, text=True, timeout=10)
        if out.returncode:
            return "unknown"
        return out.stdout.strip() + (" with local changes" if dirty.stdout.strip() else "")
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def run(starts, out, cache, fetch=http, say=print):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    log, seal = out / "search.sqlite", out / "search.sha256"
    if seal.exists():
        raise SystemExit(f"This search is already closed: {seal}. Test A runs once.")
    if log.exists():
        log.unlink()              # an interrupted run starts again from the saved answers
    db = sqlite3.connect(log)
    db.executescript(TABLES)
    begin = time.monotonic()
    starts = sorted(starts)
    meta = {"rules": RULES, "start papers": json.dumps(starts), "started": now(),
            "commit": commit(), "trail.py sha256": checksum(__file__),
            "python": platform.python_version(), "system": platform.system(),
            "sqlite": sqlite3.sqlite_version}
    db.executemany("INSERT INTO meta VALUES(?,?)", meta.items())

    sources = Sources(cache, db, fetch)
    first = TextMatch([""])
    sources.texts(starts, first)
    titles = [sources.text[p] for p in starts]
    if not all(titles):
        db.close()
        raise SystemExit("A start paper has no title, so the search can't begin.")
    match = TextMatch(titles)
    say("start titles read. Running four versions.")
    for version in VERSIONS:
        Trail(version, starts, sources, match, db).run(say)
    db.executemany("INSERT INTO meta VALUES(?,?)",
                   [("finished", now()), ("seconds", str(round(time.monotonic() - begin)))])
    db.commit()
    db.execute("VACUUM")
    db.close()
    digest = hashlib.sha256(log.read_bytes()).hexdigest()
    seal.write_text(f"{digest}  search.sqlite\n", encoding="utf-8")
    say(f"search closed. Checksum: {digest}")
    return log


def check_access():
    """Ask each service about one unrelated paper."""
    paper, good = 29456894, True
    url, params = ncbi_url("elink", dbfrom="pubmed", db="pubmed", id=paper,
                           cmd="neighbor_score", linkname="pubmed_pubmed", retmode="json")
    tests = [("PubMed", f"{url}?{urllib.parse.urlencode(params)}",
              lambda b: read_similar(b, paper)),
             ("Europe PMC", f"{EPMC}{paper}/citations?page=1&pageSize=25&format=json",
              lambda b: json.loads(b)["hitCount"])]
    for name, address, read in tests:
        try:
            read(http(name, address))
            print(f"{name}: reachable")
        except (Failed, ValueError, KeyError) as e:
            good = False
            print(f"{name}: NOT reachable ({e})")
    return good


def main():
    ask = argparse.ArgumentParser(description="Test A search. Rules: Test-A-Plan.md")
    what = ask.add_mutually_exclusive_group(required=True)
    what.add_argument("--run-test-a", action="store_true", help="the real test, once")
    what.add_argument("--check-access", action="store_true", help="can the services be reached?")
    what.add_argument("--start", help="other start papers, for a check: ID,ID,ID")
    ask.add_argument("--out", help="folder for the results of a check")
    args = ask.parse_args()
    if args.check_access:
        sys.exit(0 if check_access() else 1)
    if args.run_test_a:
        if args.out:
            ask.error("--out is only for checks with --start")
        run(START, ROOT / "results", ROOT / "private" / "cache")
        return
    starts = [int(x) for x in args.start.split(",")]
    if set(starts) & set(START):
        ask.error("use --run-test-a for the start papers of Test A")
    if not args.out:
        ask.error("--start needs --out")
    run(starts, args.out, Path(args.out) / "private_cache")


if __name__ == "__main__":
    main()
