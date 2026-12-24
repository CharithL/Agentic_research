# Plan: repeat Test A with a model picking the papers

24 December 2026, second version. It tests steps 4 to 6 of `CHARITH-HIMARI-Design.md`, version 0.5.

Charith approved the changes for Vast.ai on 24 December: Decider as the main model, PaSa's Selector as the comparison, and the code on GitHub before the run. **One thing is still his to do before he starts the run: check the question card below.**

Every rule is fixed before the run, and every choice gives its reason: a source, the first Test A, or a named person's choice.

## The question

Can a model follow the known trail that word matching lost?

Test A found 1 of the 8 known papers. On the same links as this test, word matching listed Mao but never followed it, and it put Hamey in 200th place. The other 6 papers lie behind those two, so they never came up.

## What changes, and what doesn't

| | Test A | This test |
|---|---|---|
| Start papers | Shen, Pando, CellOracle | The same 3 |
| Papers to find | 8 known papers | The same 8 |
| Links | Four versions, with and without citations | Similar Articles only, as in the design |
| Rounds | 4 | 4 |
| Papers followed | The 3 start papers, then 10 a round | The same |
| **Who picks** | **Word matching** | **A model: Decider. PaSa's Selector runs as a comparison** |
| What gets read | 150 papers a round, by word matching | Every title and abstract, by the model |
| Pass mark | 7 of 8, within 600 papers | The same, for Decider |

## The question card

The test uses two example questions from Charith's research brief, word for word:

> Developmental biology. Has anyone learned a rule from normal development alone and tested it on an unseen perturbation? A model calibrated using those perturbations is a different result.
>
> Mathematics and system identification. Has another field already established when two explanations are indistinguishable from the available observations? Look for equivalent formulations and differences in assumptions.

They are the closest written version of what the trail was about (Claude's choice).

**A fresh copy of Claude turned them into five parts on 24 December.** The Claude that wrote this plan knows the 8 papers, so its wording could give hints (Claude's choice). The fresh copy got only the text above and this instruction. It searched nothing and opened no files.

> Split this research question into 3 to 5 parts that a paper could meet. Write each part as one request that starts with "Give me papers that" and makes sense on its own. Use plain, specific words. If a word has two meanings, make the right one clear. Don't name any paper, author or tool. Don't search, and don't open any files.

**The five parts, unchanged:**

1. Give me papers that fit a mathematical or machine-learning model of how gene activity or cell types change as an embryo or tissue forms, using only normal, unaltered samples, and then test it on real experiments where a gene was switched off, a drug was added or cells were removed, none of which were used to fit, adjust or choose the model.
2. Give me papers that learn from data a mathematical rule for how cells move, divide or arrange themselves as an embryo or organ takes shape, using only normal, unaltered samples, and then test it on real experiments where a gene was switched off, a drug was added or cells were removed, none of which were used to fit, adjust or choose the rule.
3. Give me papers that prove the conditions under which two different mathematical models of a system that changes over time, or one model with two different sets of parameter values, cannot be told apart from the inputs applied to the system and the outputs measured from it, even with perfect data.
4. Give me papers that prove the conditions under which data gathered by only watching a system, without deliberately changing anything in it, cannot show which of two cause-and-effect explanations (which variable causes which) is right.
5. Give me papers that compare two or more definitions, from engineering, statistics or other fields, of when different mathematical models cannot be told apart from measured data, and say which definitions are equivalent (each implies the other) and which rest on different assumptions, such as noise-free data, known starting conditions or free choice of the inputs applied.

- **Charith checks the meaning before he starts the run.** He knows the 8 papers too, so he only corrects a wrong meaning.
- **Once the run starts, the card is fixed.** If the test fails, it doesn't get reworded and tried again on the same 8 papers. That would be fitting the test to its answers (Claude's choice).

## One round

1. Code collects the full Similar Articles list of each followed paper. Round 1 follows the 3 start papers.
2. The model reads every new title and abstract once for each part of the card. It sees nothing else about the paper.
3. Code ranks all the papers read so far. The papers that meet the most parts go first. Ties are settled by adding up a paper's probabilities for all parts, and the higher total goes first.
4. The 10 best papers that haven't been followed yet are followed in the next round.

After round 4, all the papers are ranked one last time. Each model does its own search. Both see the same PubMed lists and texts.

## Settings

| Setting | Value | Reason |
|---|---|---|
| Main model | Perplexity's Decider v1.3 | Its two ways of asking came first and second of 31 systems, narrowly, on questions that need reasoning and not just matching words [1]. That is where Test A failed |
| Its size | The original, 27 billion parameters | An 80 GB GPU holds it. A smaller 4-bit copy exists, but a stranger made it (Claude's choice) |
| How it runs | Perplexity's own loader with its default settings [2] | The published scores were measured that way |
| What it's asked | "Does the paper fully satisfy the detailed requirements of the user query?" | The words come from PaSa's instruction [3], so both models answer the same question (Claude's choice). One yes or no per paper is the way that came second in the comparison [1]. The design needs it, because it asks about each part |
| Comparison | PaSa's Selector, original size | Design 0.4 chose it. It was trained to pick papers, but only in computer science [4] |
| How it runs | PaSa's exact prompt and scoring: the probability that the first word is "True" [3, 5] | This is how its makers run it |
| Yes | A probability above 50% | PaSa's public code [6]. The same for Decider (Claude's choice) |
| Last tie | The lower PubMed ID goes first | Same as Test A |
| No abstract | The title alone is read, and the paper is marked | Same as Test A |
| List size | The first 1,000 entries | Same as Test A |
| Lists | Fetched fresh, with the date in the log | PubMed's lists change over time (Claude's choice) |
| Failed request | Tried twice more. If that fails too, it's tried again after a minute, up to 5 times. Then the run stops and can go on later. It never counts as empty | Test A's rule, plus the waiting (Claude's choice), because a lost list would waste the paid time after it |
| Interrupted run | It goes on from its saved answers, and that isn't a second run | Every answer is saved as it's made (Claude's choice) |
| Versions | Both models and the main programs are fixed to exact versions. The results list every program's version | The run can be repeated (Claude's choice) |

## Pass mark

A paper is **found** if the model read it and it's among the 600 best-ranked papers at the end.

**The test passes if Decider finds at least 7 of the 8.** PaSa's result is reported next to it, but it can't turn a fail into a pass. Two tries would make a lucky pass more likely (Claude's choice).

7 of 8 and 600 papers are both from Test A, so the results can be compared.

These are reported too, but they don't count towards the mark:

- how many of the 8 are in the top 20 and the top 100, because Claude will only check 20 papers in the real agent
- how often each model said yes to each part
- how many papers got a probability between 30% and 70%, because the design would read those in full
- for each lost paper, the first step where it was lost
- the 20 best-ranked papers, and the reading speed

## What each result leads to

| Result | Meaning | Next step, for approval |
|---|---|---|
| Decider finds 7 or 8 | Pass. The model can follow the trail | Build the rest of the design, then plan Test B |
| Decider finds 6 or fewer, PaSa finds 7 or 8 | Fail, but the comparison reached the mark | Plan Test B with PaSa's model, and report that it was the second choice |
| Both find 6 or fewer, and most lost papers, or the ones leading to them, were read but not picked | The models pick the wrong papers | Repeat with a larger model. Karpo Decision 31B also fits on this GPU [7] |
| Both find 6 or fewer, and most lost papers never came up although the papers leading to them were followed | Similar Articles doesn't reach them | Add citations |
| Decider's search didn't finish | No result | Fix the cause and give the same command again |

If Decider lost papers in both ways, the larger group decides. A tie counts as picked wrongly. This is the same rule as in Test A.

## Left out on purpose

The first searches, reading full texts, stopping early and Claude's final check are not tested here. If everything changed at once, a failure wouldn't show what went wrong (Claude's choice).

## Where it runs and what it costs

It runs on one rented 80 GB A100 on Vast.ai (Charith's choice). He signs in, pays, starts it and deletes the machine himself.

- **Time:** about 2 to 3 hours in all (Claude's estimate). Each model answers about 17,000 questions, if the lists are as long as last time.
- **Money:** about US$2 to 4 (Claude's estimate). On 24 December, the cheapest 80 GB A100 with 120 GB of disk cost between US$0.90 and 1.24 an hour, depending on the time of day.
- **Downloads:** about 71 GB. That is included, at US$5 per TB or less. Some offers charge US$40 per TB, so the download price matters.
- **Privacy:** no key and no account is used on the machine. The question card is public in this repository. The log is made on the machine, and Charith downloads it at the end.

This is a change from design 0.4, where the log would stay on Charith's computer. That rule is for real runs with unpublished ideas. This test has nothing private in it (Claude's choice).

## Checks before the real search

**Already done, without a GPU:**

- 31 tests of the code pass.
- The start script ran from beginning to end, with stand-ins for the GPU and the two models. The searches used real PubMed data about bat echolocation and had no failed request.
- Tiny random copies of both models ran in the same program versions. PaSa's reader gave the same answers as its makers' own function, apart from rounding. Decider's loader was rebuilt from Perplexity's published code for this.
- One search was interrupted on purpose. It went on from its saved answers.

**Not tested yet:** the two real models and a real GPU. That happens on the rented machine:

1. The start script checks the GPU, driver, memory, disk and PubMed before it downloads the models.
2. Before its search, each model reads 10 bat papers twice: once with a request that fits, once with one that doesn't. At least 18 of the 20 answers must be right.
3. It then measures its speed. The search doesn't start if reading would take more than 3 hours.

If Decider fails a check, the run stops. If only PaSa fails, the main result still counts. The numbers are Claude's choice.

## Steps

1. Done: the code, the tests, the question card and this plan are on GitHub.
2. Charith checks the card, rents the machine and pastes one command. `RUN-ON-VAST.md` has the steps.
3. The scoring opens the answer file only after the searches are closed and their checksums are written down.
4. Charith downloads the results, deletes the machine and sends the results to Claude.

Neither model has been tried on the known trail.

## What this test can't show

- **It's easier than real use.** The brief was written after the 8 papers were known, so its words may already fit them.
- **It's a second try on the same 8 papers.** Only Test B, with new questions, can show that the agent works.
- **It can fail on one wrong pick.** Not following Mao loses 3 of the 8 papers, and so does not following Hamey.

## Sources

1. Decision models as rerankers, Gruber, November 2026, sections 3 and 5: https://arxiv.org/abs/2611.35121
2. Perplexity's Decider v1.3, model page: https://huggingface.co/perplexity-ai/pplx-decider-v1.3
3. PaSa, `agent_prompt.json`, "get_selected": https://github.com/bytedance/pasa/blob/2aaa6a9b1e48d24a2b7e21e8551f863dad9eeb84/agent_prompt.json
4. PaSa: https://arxiv.org/abs/2501.10120, and the Selector's page: https://huggingface.co/bytedance-research/pasa-7b-selector
5. PaSa, `models.py`, lines 28 to 45: https://github.com/bytedance/pasa/blob/2aaa6a9b1e48d24a2b7e21e8551f863dad9eeb84/models.py
6. PaSa, `paper_agent.py`, lines 102 and 187: https://github.com/bytedance/pasa/blob/2aaa6a9b1e48d24a2b7e21e8551f863dad9eeb84/paper_agent.py#L102
7. Karpo Decision 31B needs 62.5 GB: https://pinggy.io/blog/best_open_source_jev_alternatives_self_hosted_decision_models/

The two questions come from Charith's research brief, 23 December 2026. The numbers for the known trail and for word matching come from Test A's log, in `results/`. The prices come from Vast.ai's search page on 24 December 2026.
