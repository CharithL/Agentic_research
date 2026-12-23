"""Test A scoring: how many of the known papers did each version choose?

Run this only after trail.py has closed the search. It checks the checksum of
the search log first, and only then opens the answers.

    python3 test_a/score.py
"""
import argparse
import hashlib
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PASS = 7
NAMES = {1: "Similar Articles only", 2: "citations only",
         3: "both, plain ranking (main version)", 4: "both, with the split"}
STEPS = {"chosen": "chosen",
         "passed over": "listed, but never chosen",
         "parent passed over": "never listed, because a paper leading to it was not followed",
         "not reached": "never listed, although the papers leading to it were followed"}


def trace(db, version, paper, answers):
    """Where one paper was found or lost in one version."""
    def one(sql, *args):
        return db.execute(sql, args).fetchone()

    kinds = [k for (k,) in db.execute(
        "SELECT DISTINCT kind FROM asked WHERE version=?", (version,))]
    marks = ",".join("?" * len(kinds))
    first = one(f"""SELECT a.round, a.source, a.kind, l.place FROM asked a
        JOIN lists l ON l.source=a.source AND l.kind=a.kind JOIN followed f
        ON f.version=a.version AND f.paper=a.source
        WHERE a.version=? AND l.paper=? AND l.kind IN ({marks})
        ORDER BY a.round, f.turn, CASE a.kind WHEN 'similar' THEN 0 WHEN 'cited' THEN 1
        ELSE 2 END LIMIT 1""", version, paper, *kinds)
    chosen = one("SELECT round, slot FROM chosen WHERE version=? AND paper=?", version, paper)
    followed = one("SELECT round FROM followed WHERE version=? AND paper=?", version, paper)
    final = one("SELECT place FROM final WHERE version=? AND paper=?", version, paper)
    best = one("SELECT MIN(place), round FROM ranking WHERE version=? AND paper=?",
               version, paper)
    if chosen:
        step = "chosen"
    elif first:
        step = "passed over"
    else:
        step, path = "not reached", []
        up = answers[str(paper)]["found through"]
        while str(up) in answers:         # the known path, from the start paper down
            path.insert(0, up)
            up = answers[str(up)]["found through"]
        for p in path:
            if not one("SELECT 1 FROM followed WHERE version=? AND paper=?", version, p):
                if one("SELECT 1 FROM ranking WHERE version=? AND paper=?", version, p):
                    step = "parent passed over"
                break
    return {"step": step,
            "first listed": first and dict(zip(("round", "through", "kind", "place"), first)),
            "chosen": chosen and dict(zip(("round", "slot"), chosen)),
            "best place when choosing": best[0] if best else None,
            "followed in round": followed and followed[0],
            "final place": final and final[0]}


def verdict(count, status, lost):
    """The table 'What each result means' in Test-A-Plan.md."""
    if status[3] != "complete":
        return "INCONCLUSIVE", ("A needed list or text failed in version 3, the main version. "
                                "Run it again when the services work.")
    if count[3] >= PASS:
        return "PASS", "Version 3, the main version, reached the mark. Use its plain rules."
    if status[4] != "complete":
        return "MAIN VERSION FAILED", (
            "Version 3 missed the mark. Version 4 is inconclusive, because a needed list or "
            "text failed. Run it again when the services work.")
    if count[4] >= PASS:
        return "MAIN VERSION FAILED", (
            "Version 3 missed the mark and version 4 reached it. Use version 4's rules, "
            "and report that they were the second choice.")
    over = [s for s in lost if s != "not reached"]
    if len(over) * 2 >= len(lost):
        return "FAIL", ("Both versions missed the mark, mostly because papers were listed but "
                        "passed over. Word matching picks the wrong papers. Next step: repeat "
                        "the test with the small model choosing.")
    return "FAIL", ("Both versions missed the mark, mostly because the links did not reach the "
                    "papers. Next step: change the links.")


def score(log, answers_file):
    log = Path(log)
    seal = log.with_name("search.sha256")
    if not seal.exists():
        raise SystemExit("The search is not closed yet. Run trail.py to the end first.")
    digest = hashlib.sha256(log.read_bytes()).hexdigest()
    if seal.read_text(encoding="utf-8").split()[0] != digest:
        raise SystemExit("The search log was changed after it was closed. Scoring stops.")

    answers = json.loads(Path(answers_file).read_text(encoding="utf-8"))["papers"]
    db = sqlite3.connect(log.resolve().as_uri() + "?mode=ro", uri=True)
    meta = dict(db.execute("SELECT name, value FROM meta"))
    result = {"search log sha256": digest, "meta": meta, "papers to find": len(answers),
              "versions": {}}
    for version, status, problems, listed, chosen, followed in db.execute(
            "SELECT * FROM versions ORDER BY version").fetchall():
        papers = {a: trace(db, version, int(a), answers) for a in answers}
        result["versions"][version] = {
            "status": status, "problems": problems, "listed": listed, "chosen": chosen,
            "followed": followed,
            "found": sum(p["step"] == "chosen" for p in papers.values()),
            "found in the final top 20": sum(
                bool(p["final place"] and p["final place"] <= 20) for p in papers.values()),
            "papers": papers}
    seen = result["versions"]
    result["different papers chosen"] = db.execute(
        "SELECT COUNT(DISTINCT paper) FROM chosen").fetchone()[0]
    result["requests"] = [
        dict(zip(("service", "status", "requests", "tries", "seconds"), row))
        for row in db.execute("SELECT service, status, COUNT(*), SUM(tries), "
                              "ROUND(SUM(seconds)) FROM requests GROUP BY 1, 2 ORDER BY 1, 2")]
    db.close()
    lost = [p["step"] for p in seen[3]["papers"].values() if p["step"] != "chosen"]
    result["result"], result["next step"] = verdict(
        {v: seen[v]["found"] for v in seen}, {v: seen[v]["status"] for v in seen}, lost)
    return result, answers


def report(result, answers):
    n, seen = result["papers to find"], result["versions"]
    out = ["# Test A result", "", f"**{result['result']}.** {result['next step']}", "",
           f"The mark is {PASS} of {n} papers chosen by version 3, the main version.", "",
           "| Version | Papers found | In the final top 20 | Listed | Chosen | Followed | Status |",
           "|---|---|---|---|---|---|---|"]
    for v, d in seen.items():
        out.append(f"| {v}: {NAMES[v]} | {d['found']} of {n} | {d['found in the final top 20']} "
                   f"| {d['listed']} | {d['chosen']} | {d['followed']} | {d['status']} |")
    for v, d in seen.items():
        if d["problems"]:
            out += ["", f"Version {v}: {d['problems']}"]
    for v, d in seen.items():
        out += ["", f"## Version {v}: {NAMES[v]}", "",
                "| Paper | Outcome | First listed | Best place when choosing | Chosen "
                "| Followed | Final place |", "|---|---|---|---|---|---|---|"]
        for a, p in d["papers"].items():
            f, c = p["first listed"], p["chosen"]
            out.append("| {} | {} | {} | {} | {} | {} | {} |".format(
                f"{answers[a]['name']} ({a})", STEPS[p["step"]],
                f"round {f['round']}, {f['kind']} list of {f['through']}, "
                f"place {f['place']}" if f else "never",
                p["best place when choosing"] or "-",
                f"round {c['round']}, {c['slot']}" if c else "no",
                f"round {p['followed in round']}" if p["followed in round"] else "no",
                p["final place"] or "-"))
    out += ["", "## Run", "",
            f"- Different papers chosen by the four versions together: "
            f"{result['different papers chosen']}"]
    out += [f"- {r['service']}, {r['status']}: {r['requests']} requests, "
            f"{r['seconds']:.0f} seconds" for r in result["requests"]]
    out += [f"- {k}: {v}" for k, v in result["meta"].items()]
    out += [f"- search log sha256: {result['search log sha256']}", "",
            "The 8 answers were known before this test, so a pass shows that the trail works. "
            "It does not show that the agent finds unknown papers.", ""]
    return "\n".join(out)


def main():
    ask = argparse.ArgumentParser(description="Test A scoring. Rules: Test-A-Plan.md")
    ask.add_argument("--log", default=ROOT / "results" / "search.sqlite")
    ask.add_argument("--answers", default=ROOT / "test_a" / "answers.json")
    args = ask.parse_args()
    result, answers = score(args.log, args.answers)
    folder = Path(args.log).parent
    (folder / "report.json").write_text(
        json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    (folder / "report.md").write_text(report(result, answers), encoding="utf-8")
    print(f"{result['result']}: {result['next step']}")
    for v, d in result["versions"].items():
        print(f"version {v}: {d['found']} of {result['papers to find']} ({d['status']})")
    print(f"Full report: {folder / 'report.md'}")


if __name__ == "__main__":
    main()
