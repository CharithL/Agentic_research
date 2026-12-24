# CHARITH–HIMARI research agent

You type a research question in plain words. The agent searches the way a careful person does on PubMed: it reads abstracts, opens similar papers, follows the useful ones and repeats. It then reports on one page whether someone has already solved the problem.

**Status, 24 December 2026:** the agent itself has not been built. Test A was run and failed: word matching found only 1 of the 8 known papers. Its repeat, with a model picking the papers, is ready to run.

**Next:** [run the repeat on Vast.ai](RUN-ON-VAST.md).

## The design

| File | What it is |
|---|---|
| [CHARITH-HIMARI-Design.md](CHARITH-HIMARI-Design.md) | The design, version 0.5, with a source or a named choice behind every decision |
| [CHARITH-HIMARI-Merged-Design.md](CHARITH-HIMARI-Merged-Design.md) | Version 0.3, which Test A tested |

## Repeat of Test A: a model picks the papers

| File | What it is |
|---|---|
| [Test-A-Repeat-Plan.md](Test-A-Repeat-Plan.md) | The fixed rules, the question card, and what each result leads to |
| [RUN-ON-VAST.md](RUN-ON-VAST.md) | How to run it on a rented GPU |
| [run_on_vast.sh](run_on_vast.sh) | The one script that does everything on that machine |
| [test_a_repeat/search.py](test_a_repeat/search.py) | The search. It never opens the papers to find |
| [test_a_repeat/readers.py](test_a_repeat/readers.py) | How the two models read a paper |
| [test_a_repeat/score.py](test_a_repeat/score.py) | The scoring. It opens the papers to find only after the search is closed |
| [test_a_repeat/card.json](test_a_repeat/card.json) | The question card |
| [test_a_repeat/test_repeat.py](test_a_repeat/test_repeat.py) | Tests that need no network and no GPU |

It uses Perplexity's Decider v1.3 (Apache 2.0) and ByteDance's PaSa Selector (CC BY-NC-SA 4.0, no commercial use). Neither model is stored here. PaSa's instruction in `readers.py` comes from [its code](https://github.com/bytedance/pasa), under Apache 2.0.

## Test A: word matching picks the papers

| File | What it is |
|---|---|
| [results/report.md](results/report.md) | The result: fail, 1 of 8 |
| [Test-A-Plan.md](Test-A-Plan.md) | The fixed rules |
| [RUN-TEST-A.md](RUN-TEST-A.md) | Instructions for running it |
| [test_a/](test_a) | The search, the scoring, the 8 papers to find, and tests |

Test A's code needs Python 3.9 or later and no other packages.
