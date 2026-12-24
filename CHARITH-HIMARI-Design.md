# CHARITH–HIMARI design, version 0.5

24 December 2026. Charith approved the steps, the two additions, and the change to Decider on Vast.ai. A few smaller details are marked **New**. They need his approval before the agent is built.

Test A was run, and it failed. The code for its repeat is ready. The agent itself has not been built.

Every decision gives its reason: a source, or a named person's choice.

## What it does

You type a research question in plain words. The agent searches PubMed and OpenAlex and reads every title and abstract it finds. It sends the most useful papers back to PubMed for similar articles, and repeats. You get one page that says whether someone has already solved the problem.

> Question → question card → first searches → read everything → the 10 best leads → their Similar Articles → read again, for up to 4 rounds → check the best 20 → one page

You submit the question, check the question card and start the final check. For a real run, you also rent a GPU.

"The known trail" below means the manual PubMed search that started from 3 papers and led to 8 others.

## What changed

**Since version 0.4**

- **Perplexity's Decider does the reading.** PaSa's Selector is now the comparison in the next test.
- **The next test runs on a rented GPU too** (Charith's choice). Version 0.4 used his own GPU for tests.

**Since version 0.3**

- **Word matching is gone.** Test A found only 1 of the 8 known papers, because word matching ranked the wrong papers first.
- **Nothing is cut before it's read.** Version 0.3 let the model read 150 papers a round, chosen by word matching. That cut lost Hamey, which leads to 3 other papers.
- **A question card** settles the meaning of the question before anything is searched.
- **Addition 1:** the model reads the full text of papers it's unsure about.
- **Addition 2:** the search stops early once the question is answered. Otherwise it pauses after 4 rounds, and you decide.
- **Real runs use a rented GPU** (Charith's choice).

## The steps

### 1. You submit the question

You type it in the Claude app, in your own words. You can add papers you already know.

- Charith's idea.

### 2. Claude writes a question card

The card holds:

- 3 to 5 parts that a solution has to meet
- the meaning of any word that has two
- the searches for PubMed and OpenAlex, and one spare search

You check the meaning before anything runs.

- Charith's idea: a model works out the question and the searches.
- Source: Claude's searches found about 21% of the right papers. Untrained small models' searches found about 7% [1].
- Claude's choice: your check, because a wrong meaning would spoil every later step.

### 3. Code sends the searches

It keeps the first 50 results of each search, merges duplicates and adds your own papers. A failed search is tried twice more, and it never counts as "nothing found".

- Charith's idea: both databases.
- ChatGPT's choice, from version 0.3: 50 results.
- Source: an earlier tool, `PRISMA_REEARCH`, returns an empty list when a request fails, so an error looks like "no papers" [2].

### 4. A model reads every title and abstract

For each part of the question, Decider says how likely it is that the paper fits. Above 50% counts as yes. A paper that meets every part is a possible answer. A paper that meets some parts is a lead. Nothing is deleted.

- Charith's idea: a model reads every paper and sorts it.
- Source: 31 systems were compared on questions that need reasoning and not just matching words. Decider's two ways of asking came first and second, narrowly [3]. This design uses the second one, a yes or no for each paper, because it needs an answer for each part. Over all the test sets, that way came 11th.
- Claude's choice: the original model and not a smaller copy, because an 80 GB GPU holds it and a stranger made the 4-bit copy.
- Claude's choice: one part at a time. The question comes from PaSa's instruction, which asks whether a paper "fully satisfies" the request [4].

**Unsure papers (addition 1).** If the model is 30% to 70% sure about a part, and code may fetch the full text, the model reads that too, in short pieces.

- Source: in one study, GPT-4 caught 98% of the relevant papers from abstracts and 97% from full texts [5]. So reading every paper in full isn't worth the time.
- Source: small models get weaker on long texts [6]. That's why it reads pieces.
- **New.** Claude's choice: 30% to 70%. The next test counts how many papers that is, and the range can change before this part is built.

### 5. The 10 best leads go back to PubMed

Code collects the full Similar Articles list of each one. Leads that meet the most parts go first. For papers that aren't in PubMed, code asks OpenAlex for related papers and citations.

- Charith's idea: useful papers go back to PubMed.
- Source: 6 of the 8 known papers sat below 20th place in the list where they first appeared. So the full list is needed.
- Both earlier designs' choice: 10 a round.
- Claude's choice: the order.
- **New.** Claude's choice: if two leads meet the same number of parts, the one with the higher total goes first. The total adds up how sure the model is about each part.
- Claude's choice: no citations for PubMed papers. They made the list 2.6 times longer in Test A, and the known trail doesn't need them. One comparison found that citations help [7], so they are the first thing to add if the test shows that papers can't be reached.

### 6. It repeats

Steps 4 and 5 repeat with the new papers.

- **A paper meets every part (addition 2):** you ask Claude to check it. If Claude confirms it, the search stops. **New:** the search carries on during the check, so a rented GPU doesn't cost money while it waits.
- **4 rounds are done (addition 2):** the search pauses, and you decide whether to go on. The log keeps everything, so the rented machine can be deleted in the meantime.
- **A round finds nothing useful:** it tries the spare search once, then stops.

Reasons:

- Charith's idea: repeat until the question is answered.
- Source: the known trail needed 3 rounds.
- Claude's choice: a limit, because the search would never end if nobody has solved the problem.

### 7. Claude checks the best 20

You start this with one message. Claude reads the full text where that's free. For each part it answers yes, no or unknown, with a quote, and code confirms that the quote is really in the paper. At least 4 of the 20 places go to papers that argue against the best match. If there are fewer, the report says so.

- Source: under 10% of what small models kept was relevant [8]. A stronger model has to check it.
- From version 0.3: the quotes, and the 4 places.

### 8. You get one page

It says solved, partly solved, shown not to work, conflicting, or nothing found within these limits. It lists up to 5 papers, with quotes and the path to each one. It never says "new".

- Source: AI judges changed their verdict on over half of the same idea pairs when only the prompt changed [9].

### The log

One file keeps every search, paper, answer and decision. Every request is marked complete, empty, cut short or failed.

- From version 0.3.

## Where it runs

| | Repeat of Test A | Real runs |
|---|---|---|
| Question card and final check | Claude app | Claude app |
| Searches, log and report | The rented machine. You download them at the end | Your computer |
| Reading | A rented 80 GB A100 on Vast.ai | The same |
| Model | Decider, original, about 54 GB [10]. PaSa's Selector as the comparison, 15.2 GB [11] | The one that passes the test |
| Cost | About US$2 to 4 | About US$2 to 3 a question |

- Charith's choice, 24 December: Vast.ai for the test and for real runs.
- Source: Decider needs about 49 GB of GPU memory plus room to work [10], so a 48 GB GPU is too small.
- Source: on Vast.ai's search page on 24 December 2026, the cheapest 80 GB A100 with 120 GB of disk cost between US$0.90 and 1.24 an hour, depending on the time of day.
- Claude's estimate: 1.5 to 2 hours a question. That is about 3,500 papers, as in Test A, read for 3 to 5 parts. The repeat of Test A measures the true speed.

**Rules for the rented GPU in real runs (New)**

- Only the model, the papers' public texts and the parts of the question go there. The log, the report and all keys stay on your computer (Claude's choice).
- The machine's owner may be able to see the parts. If they would give away an unpublished idea, use Vast.ai's "Secure Cloud" filter, which shows only vetted data centres [13].
- You sign in, rent and pay yourself. The smallest payment is US$5 [14].
- Delete the machine after every run. A stopped machine still costs storage [15].
- A bigger model is used only if a test shows that it picks better (Claude's choice).

## Known limits

- **Picking biology papers is untested.** No such test of Decider was found, and PaSa's Selector was trained only on computer-science papers [12]. The repeat of Test A checks this first.
- **PaSa's Selector can't be used commercially.** Its licence doesn't allow it [11]. Decider's licence, Apache 2.0, does [10].
- **Not every paper can be read in full.** In Test A's first round, code could fetch the full text of 44% of the papers. You can add the PDF when a paywalled paper matters.
- **It can miss papers.** "Nothing found" never means that nothing exists.

## Tests

- **Test A again, with a model picking:** can it follow the known trail? The rules are in `Test-A-Repeat-Plan.md`.
- **Test B:** does the agent work on new questions? It keeps the rules of version 0.3: 10 new questions and 2 trick questions, compared with free tools. It needs its own approval and budget.
- **Open question for Charith:** should Ai2's Asta be one of the tools in Test B?

## Order of work

1. Done: Test A. It failed, with 1 of 8.
2. Done: the plan, the code and the question card for the repeat. They are on GitHub.
3. Now: Charith checks the question card, then runs the test once on Vast.ai.
4. If it passes: approve the details marked **New**, build the other steps, then plan Test B.

## Sources

1. DeepRetrieval: https://arxiv.org/html/2503.00223v3
2. PRISMA_REEARCH adapter, lines 86 to 135: https://github.com/CharithL/PRISMA_REEARCH/blob/69a9a69667a104695ce1d1a107a835a663ae24e5/sources/async_sources.py#L86-L135
3. Decision models as rerankers, Gruber, November 2026: https://arxiv.org/abs/2611.35121
4. PaSa, `agent_prompt.json`, "get_selected": https://github.com/bytedance/pasa/blob/2aaa6a9b1e48d24a2b7e21e8551f863dad9eeb84/agent_prompt.json
5. Screening with abstracts and full texts, Cao and others: https://doi.org/10.7326/ANNALS-24-02189
6. HELMET: https://arxiv.org/abs/2410.02694
7. Methods that start from known papers, Sjögårde and Ahlgren: https://arxiv.org/abs/2403.09295
8. Small models for screening titles and abstracts, Sciurti and others: https://doi.org/10.1017/rsm.2025.10044
9. Old Ideas, Novel Problems: https://arxiv.org/abs/2610.02022
10. Perplexity's Decider v1.3, model page and licence: https://huggingface.co/perplexity-ai/pplx-decider-v1.3
11. PaSa's Selector, model page and licence: https://huggingface.co/bytedance-research/pasa-7b-selector
12. PaSa: https://arxiv.org/abs/2501.10120
13. Vast.ai, security questions: https://docs.vast.ai/guides/reference/faq/security
14. Vast.ai, quick start: https://docs.vast.ai/documentation/get-started/quickstart
15. Vast.ai, billing: https://docs.vast.ai/guides/instances/billing

The numbers for the known trail and Test A come from Test A's log, in `results/`, and from PubMed Similar Articles lists saved on 23 December 2026.
