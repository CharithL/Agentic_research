"""Scoring for the repeat of Test A. It opens the papers to find only after the searches are closed.

    python test_a_repeat/score.py
"""
import argparse
import hashlib
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PASS = 7                # papers to find for a pass
WITHIN = 600            # a found paper is among this many best-ranked papers
UNSURE = (0.3, 0.7)     # design: a paper this unsure would be read in full
MAIN, COMPARISON = "decider", "pasa"
NAMES = {MAIN: "Perplexity Decider v1.3", COMPARISON: "PaSa Selector"}


def opened(folder):
    """The closed log of one search, or the reason why there is none."""
    log, seal = Path(folder) / "search.sqlite", Path(folder) / "search.sha256"
    if not seal.exists():
        return None, "The search didn't finish."
    if seal.read_text(encoding="utf-8").split()[0] != hashlib.sha256(log.read_bytes()).hexdigest():
        return None, "The log was changed after it was closed."
    return sqlite3.connect(log.resolve().as_uri() + "?mode=ro", uri=True), ""


def trace(db, paper, answers):
    """Where one paper was found, or the first step where it was lost."""
    def one(sql, *args):
        return db.execute(sql, args).fetchone()

    first = one("SELECT f.round, l.source, l.place FROM lists l JOIN followed f ON f.paper=l.source "
                "WHERE l.paper=? ORDER BY f.turn LIMIT 1", paper)
    final = one("SELECT place, met, total FROM final WHERE paper=?", paper)
    followed = one("SELECT round FROM followed WHERE paper=?", paper)
    best = one("SELECT MIN(place) FROM ranking WHERE paper=?", paper)
    lost_at = None
    if final:
        step = "found" if final[0] <= WITHIN else "ranked too low"
        lost_at = None if step == "found" else paper
    else:
        path, up = [], answers[str(paper)]["found through"]
        while str(up) in answers:             # the known path, from the start paper down
            path.insert(0, up)
            up = answers[str(up)]["found through"]
        step, lost_at = "never came up", paper
        for p in path:
            if not one("SELECT 1 FROM followed WHERE paper=?", p):
                lost_at = p
                if one("SELECT 1 FROM final WHERE paper=?", p):
                    step = "a paper leading to it was read but not followed"
                break
    return {"step": step, "lost at": lost_at,
            "first came up": first and dict(zip(("round", "through", "place"), first)),
            "best place": best and best[0], "followed in round": followed and followed[0],
            "final place": final and final[0], "parts met": final and final[1],
            "total": final and round(final[2], 3),
            "probabilities": [round(p, 3) for (p,) in db.execute(
                "SELECT probability FROM answers WHERE paper=? ORDER BY part", (paper,))]}


def measure(folder, answers):
    """Everything the report says about one search."""
    db, reason = opened(folder)
    check = Path(folder) / "check.json"
    result = {"status": "no result", "problems": reason,
              "check": json.loads(check.read_text(encoding="utf-8")) if check.exists() else None}
    if not db:
        return result
    papers = {a: trace(db, int(a), answers) for a in answers}
    listed, read, followed = db.execute("SELECT * FROM outcome").fetchone()
    places = [p["final place"] for p in papers.values() if p["final place"]]
    result.update({
        "status": "complete", "listed": listed, "read": read, "followed": followed,
        "found": sum(p["step"] == "found" for p in papers.values()),
        "in the top 20": sum(p <= 20 for p in places), "in the top 100": sum(p <= 100 for p in places),
        "papers": papers,
        "yes for each part": [n for (n,) in db.execute(
            "SELECT SUM(probability > 0.5) FROM answers GROUP BY part ORDER BY part")],
        "unsure papers": db.execute(
            "SELECT COUNT(DISTINCT paper) FROM answers WHERE probability BETWEEN ? AND ?",
            UNSURE).fetchone()[0],
        "without abstract": db.execute(
            "SELECT COUNT(*) FROM final JOIN papers USING(paper) WHERE NOT has_abstract").fetchone()[0],
        "best 20": [dict(zip(("place", "paper", "met", "title", "year"), row)) for row in db.execute(
            "SELECT place, paper, met, title, year FROM final JOIN papers USING(paper) "
            "ORDER BY place LIMIT 20")],
        "requests": [dict(zip(("status", "requests"), row)) for row in db.execute(
            "SELECT status, COUNT(*) FROM requests GROUP BY 1 ORDER BY 1")],
        "meta": dict(db.execute("SELECT name, value FROM meta"))})
    db.close()
    return result


def verdict(main, other):
    """The table 'What each result leads to' in Test-A-Repeat-Plan.md."""
    if main["status"] != "complete":
        return "NO RESULT", "The main search didn't finish. Fix the cause and give the same command again."
    if main["found"] >= PASS:
        return "PASS", "Decider can follow the trail. Next: build the rest of the design, then plan Test B."
    if other["status"] == "complete" and other["found"] >= PASS:
        return "FAIL", ("Decider missed the mark, but PaSa's Selector reached it. Next: plan Test B with "
                        "PaSa's model, and report that it was the second choice.")
    steps = [p["step"] for p in main["papers"].values() if p["step"] != "found"]
    picked_wrong = sum(s != "never came up" for s in steps)
    if picked_wrong * 2 >= len(steps):
        return "FAIL", ("Most lost papers, or the ones leading to them, were read but not picked. "
                        "Next: repeat with a larger model.")
    return "FAIL", ("Most lost papers never came up, although the papers leading to them were followed. "
                    "Next: add citations.")


def score(folder, answers_file):
    folder = Path(folder)
    if not any((folder / m / "search.sha256").exists() for m in (MAIN, COMPARISON)):
        raise SystemExit("No search is closed yet, so the papers to find stay closed too.")
    answers = json.loads(Path(answers_file).read_text(encoding="utf-8"))["papers"]
    result = {"models": {m: measure(folder / m, answers) for m in (MAIN, COMPARISON)}}
    result["result"], result["next step"] = verdict(*result["models"].values())
    return result, answers


def report(result, answers):
    n, models = len(answers), result["models"]
    names = {int(a): d["name"] for a, d in answers.items()}
    out = ["# Repeat of Test A: result", "", f"**{result['result']}.** {result['next step']}", "",
           f"The mark is {PASS} of {n} known papers among the {WITHIN} best-ranked, for the main model.", "",
           "| Model | Found | In the top 20 | In the top 100 | Papers read | Status |",
           "|---|---|---|---|---|---|"]
    for m, d in models.items():
        role = "main" if m == MAIN else "comparison"
        out.append(f"| {NAMES[m]} ({role}) | " + (
            f"{d['found']} of {n} | {d['in the top 20']} | {d['in the top 100']} | {d['read']} "
            if "found" in d else "- | - | - | - ") + f"| {d['status']} |")
    for m, d in models.items():
        out += ["", f"## {NAMES[m]}", ""]
        if d["problems"]:
            out += [f"Problem: {d['problems']}", ""]
        if d["check"]:
            c = d["check"]
            out += [f"- Set-up check: {c['right answers']} of {c['answers']} right, "
                    f"{c['readings a second']} readings a second"]
        if "found" not in d:
            continue
        out += [f"- Yes for each part of the card: {', '.join(map(str, d['yes for each part']))} papers",
                f"- Papers with a probability between 30% and 70%: {d['unsure papers']}",
                f"- Papers without an abstract: {d['without abstract']}", "",
                "| Known paper | Outcome | First came up | Best place | Followed | Final place | Parts met |",
                "|---|---|---|---|---|---|---|"]
        for a, p in d["papers"].items():
            f, lost = p["first came up"], p["lost at"]
            step = p["step"] + (f" ({names[lost]})" if lost and lost != int(a) else "")
            out.append("| {} ({}) | {} | {} | {} | {} | {} | {} |".format(
                answers[a]["name"], a, step,
                f"round {f['round']}, list of {f['through']}, place {f['place']}" if f else "never",
                p["best place"] or "-",
                f"round {p['followed in round']}" if p["followed in round"] else "no",
                p["final place"] or "-", "-" if p["parts met"] is None else p["parts met"]))
        out += ["", "The 20 best-ranked papers:", ""]
        out += [f"{b['place']}. {b['title']} ({b['year']}, PubMed {b['paper']}, "
                f"{b['met']} parts)" for b in d["best 20"]]
        out += ["", "Run:", ""]
        out += [f"- {k}: {v}" for k, v in d["meta"].items()]
        out += [f"- requests {r['status']}: {r['requests']}" for r in d["requests"]]
    out += ["", "The 8 papers were known before this test, and this is a second try on them. A pass shows that "
            "the model can follow the trail. It doesn't show that the agent works on new questions.", ""]
    return "\n".join(out)


def main():
    ask = argparse.ArgumentParser(description="Scoring. Rules: Test-A-Repeat-Plan.md")
    ask.add_argument("--results", default=ROOT / "results_repeat")
    ask.add_argument("--answers", default=ROOT / "test_a" / "answers.json")
    args = ask.parse_args()
    result, answers = score(args.results, args.answers)
    text = report(result, answers)
    (Path(args.results) / "report.json").write_text(
        json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (Path(args.results) / "report.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
