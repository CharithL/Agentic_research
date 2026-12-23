# CHARITH–HIMARI merged design, version 0.3

23 December 2026. Only the code for Test A has been written. Test A has not been run, and the agent itself has not been built.

This merges ChatGPT's architecture v0.1 with Claude's pipeline, and adds the points that held up in ChatGPT's review of version 0.2. Every decision gives its reason, marked either as a source or as a choice, with whose choice it was. The exact rules for Test A are in `Test-A-Plan.md`.

## What changed since version 0.2

- Ranking uses only two signals, and every paper has both. That settles whether to add or average (step 3).
- The first round takes papers from each search in turn (step 3).
- The small model may answer "unsure" (step 4).
- The final check covers whether a paper really supports the claim, and not only whether the quote is there (step 8).
- Test A has one named main version, and a planned next step for every result.
- Test B accepts other papers that do the job, and its pass mark no longer leans on a source.

## What it does

You type a research question in plain words. The agent then does what was done by hand on PubMed: read abstracts, open the similar papers, follow the useful ones and repeat. You get one page that says whether someone has already solved the problem.

> Question → first search → choose 150 papers → read → follow the best 10 → collect their links → rank → choose the next 150, up to 600 in all → check the best 20 → one-page report

"The known trail" below means the manual PubMed search that started from 3 papers and led to 8 others.

## The steps

### 1. Question

The agent keeps your exact words as the first search. A small model adds three more: the same problem described by its inputs and outputs, the same problem in another field's words, and known failures or limits.

- Taken from: ChatGPT's design.
- Source: three research reports written from one prompt listed 13 extra studies, and only one study appeared in more than one report. One wording isn't enough.
- Source: in the INSPIRE benchmark, the largest loss was papers that the search never found [7]. So this design puts its effort into searching widely.

### 2. First search

Each of the four searches runs on PubMed and OpenAlex and keeps the first 50 results. If you give start papers, their links (step 6) join the first round.

- Taken from: both designs. PubMed covers only biomedicine, so OpenAlex covers the other fields.
- Source: in an earlier check, two plain questions found 2 of the 8 known papers. That is enough to start a trail, but not to finish one.
- ChatGPT's choice: 50 results. Collecting more costs little, because step 3 decides what gets read.

### 3. Ranking

**First round.** The agent takes papers from each search list in turn, best first, until it has 150. Links from start papers count as one more list, ordered by word match.

- Claude's choice: a paper written in another field's words would do badly on a word match, and finding such papers is the point of the third search.

**Later rounds.** Every paper not chosen yet gets two ranks:

- how well its title and abstract match the closest of the four searches
- how many followed papers link to it, counting each followed paper once

A rank counts as 1 ÷ (60 + rank), and the two are added. The best 150 are chosen.

- Taken from: ChatGPT's review.
- Source: adding 1 ÷ (60 + rank) is the published method, and 60 was close to the best value tested there [8].
- Source: both earlier rules had a flaw. Adding up to three ranks favoured papers that were in more lists. Averaging them, which was Claude's rule in version 0.2, punished a paper for one extra weak rank: ranks 1 and 1 average 0.0164, but ranks 1, 1 and 123 average 0.0128. With two ranks for every paper, adding and averaging give the same order.
- Source: a paper's place in a Similar Articles list no longer counts. That costs little on the known trail, where 6 of the 8 papers sat below 20th place.
- Claude's choice: match abstracts as well as titles, because abstracts are free and say much more.

Whether some of the 150 places should be kept for less obvious papers is what Test A decides.

### 4. Reading

A small model reads the title and abstract of each chosen paper and answers two separate questions:

- Lead: could this paper take the search somewhere useful?
- Evidence: does it solve the question, solve part of it, show that it can't work, or none of these? It quotes one sentence.

It may answer "unsure", for example when there is no abstract. Unsure papers stay in play. The model never deletes a paper, and everything it passes over stays in the log.

- Taken from: ChatGPT's design and review (two answers, "unsure", nothing deleted) and Claude's design (a model does the reading).
- Source: in the known trail, one paper (Mao) led to two others that were needed. A paper can matter as a lead.
- Source: small models caught up to 100% of the relevant papers in three systematic reviews, but under 10% of what they kept was relevant [1]. They can sort papers, but they shouldn't give the final answer.
- Claude's choice: the model is required, because reading is the work the agent is meant to take over. The first one to try is Llama 3.1 8B on your own computer, because that study ran it for free. Whether your computer is fast enough gets checked before Test B.

### 5. Following

The 10 best leads that haven't been followed yet go on to step 6.

- Both designs' choice: 10 a round. The known trail followed 2 or 3 a round.

### 6. Links

For each followed paper, the agent collects the full PubMed Similar Articles list, the papers it cites and the papers that cite it. It keeps every path, so you can see how each paper was found. The new papers go back to step 3.

- Taken from: both designs.
- Source: 6 of the 8 known papers sat below 20th place in the list where they first appeared. The deepest was 123rd.
- Source: in a comparison of methods that start from known papers, combined citation links found more than Similar Articles did, and using both was slightly better still [2].
- Claude's choice: biomedical citations come from Europe PMC, because it's free and needs no key. It listed more citing papers than PubMed for one unrelated paper (275 against 212), but one example can't show that it's more complete. Other fields use OpenAlex.

### 7. Stopping

The agent chooses at most 4 rounds of 150, so 600 papers in all. If a round finds nothing useful, it tries one new search before it stops. The report lists what was left unexplored.

- Source: the known trail needed 3 rounds of links, and that is what remains after the first search.
- Source: across 66 reviews, adding the 500 best-ranked papers from citation links to a PubMed search raised the share of relevant papers found from 75% to 91%. Taking every linked paper reached 97%, but added a median of 6,450 papers [3].
- ChatGPT's choice: one limit of 600, and a new search after an empty round.

### 8. Checking

You start this step with one message in the Claude app. Claude reads the best 20 papers, in full where the text is free.

- For each condition in the question, it records yes, no or unknown, with a quote. Code confirms that the quote is really in the paper.
- It checks whether the methods, the test conditions and the limits support the claim. A correct quote can still be misread.
- A paper with only an abstract is marked provisional.
- At least 4 of the 20 places go to papers that argue against the best match. If there are fewer, the report says so.

Reasons:

- Taken from: Claude's design (a stronger model reads 20, code checks the quotes) and ChatGPT's design and review (the rest).
- Source: small models keep too many wrong papers [1], so a stronger one decides what reaches the report.
- Claude's choice: this stays a manual step for now. Starting it automatically would need paid calls, and the limit is US$0.

### 9. Report

One page with up to 5 findings, including the strongest argument against. Each finding is marked as one of these: solves it, solves part of it, shown not to work under stated conditions, or conflicting. If nothing turns up, the report says "nothing found within these limits". It never says "new". You make the final decision.

- Taken from: both designs.
- Source: AI judges changed their novelty verdict on more than half of the same idea pairs when only the prompt changed [4].

### 10. Log

One SQLite file keeps every search, paper, path and decision. Every request is marked complete, empty, cut short or failed. A failed request is tried twice more, and it never counts as "no papers found".

- Taken from: both designs, with the four marks from ChatGPT's review.
- Source: `PRISMA_REEARCH` returns an empty list when a request fails, so an error looks like "no papers" [5]. `intake.py` in `VIRTUAL_EMBRYO` already keeps the two apart, so the log starts from it [6].

## Cost and data

- No paid services. The agent stops before any paid call (ChatGPT's choice). PubMed and Europe PMC are free, OpenAlex has a free daily allowance, and the small model runs on your computer. Step 8 uses your normal Claude app allowance.
- Nothing is uploaded automatically. Keys, abstracts and private notes never go into this repository.

## Later, or not at all

- Next, if Test A passes: a GitHub search for existing code. Code is critical to the goal, but the trail has to work first (Claude's choice).
- Only if a question needs it: a dataset search (Claude's choice).
- Left out (Claude's choice): ASReview, because a person has to keep labelling papers. LEADS, because it was built for clinical reviews. Teams of agents, because one loop does this job.

## Test A: can it redo the known trail?

Test A starts from the 3 known papers, uses no AI model, and compares four versions: Similar Articles only, citations only, both with plain ranking, and both with ChatGPT's protected places. The main version is both links with plain ranking. It passes if at least 7 of the 8 known papers are among the 600 it chooses.

All rules, and what each result leads to, are in `Test-A-Plan.md`. An independent agent runs the test by following `RUN-TEST-A.md`.

## Test B: does it work on new questions?

This needs its own approval after Test A.

- 10 new questions from at least 3 fields, with their key papers kept hidden. Before any search, you write down what a useful paper must show for each question.
- 2 trick questions, whose closest papers look like a solution but miss a condition.
- The same questions go to free Consensus, PaperSeek and a plain text search. The results are mixed, so the judge can't see which tool found what. A tool that can't be used is left out, and the report says so.

**Pass, all three needed**

- A paper that meets the conditions is among the first 5 for at least 7 of the 10 questions. It doesn't have to be the hidden one. Finding the hidden one is counted separately.
- That is at least 2 questions more than the best of the other tools.
- There is no false "solves it" on the trick questions.

If it fails, building stops and the best free tool is used instead. If the results are mixed, nothing more is built until you have reviewed them.

- Both designs' choice: 7 of 10. ChatGPT's choice: the lead of 2, the trick questions and the mixed results. No source sets these numbers.
- Claude's choice: the free tools stay in the pass mark, compared the way you would really use them. ChatGPT's review would report them separately unless their limits match. But the decision here is whether to build this or use a free tool, so that is the comparison that counts.
- Ten questions can catch a bad agent, but they can't prove a good one.

## Order of work

1. Done: write the code for Test A and check it on unrelated papers.
2. Done: publish this design, the Test A plan and the code.
3. Next: an independent agent runs Test A once, exactly as published.
4. Then: review the result. Nothing else is built before the next approval.

## Sources

1. Small models for screening titles and abstracts, Sciurti and others (PubMed 41635943): https://doi.org/10.1017/rsm.2025.10044
2. Methods that start from known papers, Sjögårde and Ahlgren: https://arxiv.org/abs/2403.09295
3. BibliZap evaluation: https://www.cambridge.org/core/journals/research-synthesis-methods/article/biblizap-an-exploratory-evaluation-of-an-automated-multilevel-citation-searching-tool-for-systematic-and-rapid-reviews/8E4A482BEFFDDF38E7835D596FDF1489
4. Old Ideas, Novel Problems: https://arxiv.org/abs/2610.02022
5. PRISMA_REEARCH adapter, lines 86 to 135: https://github.com/CharithL/PRISMA_REEARCH/blob/69a9a69667a104695ce1d1a107a835a663ae24e5/sources/async_sources.py#L86-L135
6. intake.py, lines 104 to 193: https://github.com/CharithL/VIRTUAL_EMBRYO/blob/e5dc578c6634a5a52f28f4d95c24470437841cb3/research/charith_himari/intake.py#L104-L193
7. INSPIRE: https://arxiv.org/abs/2609.33233
8. Reciprocal rank fusion, Cormack, Clarke and Büttcher: https://doi.org/10.1145/1571941.1572114

The numbers for the known trail come from PubMed Similar Articles lists saved on 23 December 2026.
