# CHARITH–HIMARI research agent

You type a research question in plain words. The agent searches the way a careful person does on PubMed: it reads abstracts, opens similar papers, follows the useful ones and repeats. It then reports on one page whether someone has already solved the problem.

**Status, 23 December 2026:** the design is written and the first test is ready. Test A has not been run yet, and the agent itself has not been built.

| File | What it is |
|---|---|
| [CHARITH-HIMARI-Merged-Design.md](CHARITH-HIMARI-Merged-Design.md) | The design, with a source or a named choice behind every decision |
| [Test-A-Plan.md](Test-A-Plan.md) | The fixed rules for Test A, and what each result leads to |
| [RUN-TEST-A.md](RUN-TEST-A.md) | Instructions for the independent agent that runs Test A |
| [test_a/trail.py](test_a/trail.py) | The search. It never reads the papers to find |
| [test_a/score.py](test_a/score.py) | The scoring. It opens the papers to find only after the search is closed |
| [test_a/answers.json](test_a/answers.json) | The 8 papers to find |
| [test_a/test_trail.py](test_a/test_trail.py) | Tests that need no network |

The code needs Python 3.9 or later and no other packages.
