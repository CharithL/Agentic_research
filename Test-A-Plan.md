# Test A plan: can the agent redo the known trail?

Version 0.3, 23 December 2026. Test A has not been run yet. An independent agent runs it by following `RUN-TEST-A.md`. Every rule is fixed before the run. A changed rule makes a new version, with its own result.

## The question

Can the trail bring the 8 known papers to the reader, with no AI model and no human choices?

## What the search gets

Three PubMed IDs and nothing else: 36198796 (Pando), 36755098 (CellOracle) and 34035278 (Shen).

The 8 papers to find are 36434499 Mao, 28584094 Hamey, 35030198 Handzlik, 22034917 Szederkényi, 37992051 Araujo 2023, 41006334 Chevalier, 25416748 Chen and 29717141 Araujo 2018. They sit in a separate answer file, with the known path to each one. The scoring code opens that file only after the search log is closed and its checksum is written down.

## Four words with exact meanings

- **Listed:** the paper appeared in a collected list.
- **Chosen:** it took one of the 150 places in a round.
- **Followed:** the agent collected its links.
- **Checked:** someone read the source and confirmed what it shows. Test A never does this.

## The four versions

| Version | Links used | How 150 papers are chosen | How up to 10 are followed |
|---|---|---|---|
| 1 | Similar Articles | best score | best score |
| 2 | Citations, both directions | best score | best score |
| **3, the main version** | Both | best score | best score |
| 4 | Both | 75 best score, 30 from less-used branches, 30 from deep in the lists, 15 random | 5 best score, 3 from less-used branches, 2 from the deep or random places |

- Version 4 is ChatGPT's split. Versions 1 and 2 only show which kind of link did the work.
- Claude's choice: version 3 is the main one. ChatGPT's review names version 4, because the split is its central idea. The split adds rules that nothing has tested, so it has to earn its place against the plain version.

## One round

1. **Follow.** Round 1 follows the 3 start papers, lowest PubMed ID first. Each later round follows up to 10 papers that were chosen but not followed yet.
2. **Collect** the links of each followed paper.
3. **Choose** 150 papers that were listed but not chosen yet. If fewer are left, all of them are chosen.

After 4 rounds, a version has followed at most 33 papers and chosen at most 600. The 3 start papers never count as chosen.

## The score

- **Text rank:** how well the title and abstract match the closest of the 3 start titles.
- **Link rank:** how many different followed papers link to it, using only the kinds of link that the version allows.
- **Score:** 1 ÷ (60 + text rank) + 1 ÷ (60 + link rank). Higher is better.

Both ranks are worked out once at the start of each choice, within the group being chosen from: papers listed but not chosen, papers chosen but not followed, or all chosen papers for the final order.

## Fixed settings

| Setting | Value | Reason |
|---|---|---|
| Text | Title and abstract from PubMed. No abstract: title only, with a mark. No text at all: last in the text rank, with a mark | ChatGPT's review |
| Search text | The 3 start titles only | ChatGPT's design. The research question was worded after the 8 papers were known, so it could give hints |
| Closest title | Each start title is matched on its own. A paper's best place of the three decides its text rank | Claude's choice, so that one start paper's topic can't take all the places |
| Words | Lower case, accents removed, split at anything that isn't a letter or number, single characters dropped, Lucene's 33 default English stop words dropped, plurals treated as singular (Harman's S rule, for words longer than 3 characters) | Claude's choice: standard and easy to repeat |
| Text formula | BM25 with k1 = 1.2 and b = 0.75. Word counts come from all papers listed so far in that version | Source: the defaults in Lucene, a widely used search library [1] |
| Ties | Tied papers share their average rank. A last tie goes to the lower PubMed ID | ChatGPT's review |
| Links | A followed paper counts once, even if it links in several ways | ChatGPT's review |
| Eligible papers | Any listed paper with a PubMed ID, except the 3 start papers. Others are only counted in the log | Claude's choice: the text comes from PubMed, and all 11 known papers have a PubMed ID |
| List size | The first 1,000 entries of each list. Longer lists are marked as cut | Claude's choice, so that one highly cited paper can't flood a round |
| Random places | The papers with the smallest SHA-256 of `20261223:round:PubMed ID` | Claude's choice, so that every computer draws the same papers |

## Extra rules for version 4

The 150 places are filled in this order, and a paper can take only one. Unused places go to the best remaining scores.

1. **75 best scores.**
2. **30 from less-used branches.** A branch is one start paper combined with one type of link: similar, cited or citing. That makes 9 branches. A paper belongs to the start paper it descends from and to the type of link that first listed it. If several followed papers listed it first in the same round, the one followed earliest counts. Each place goes to the branch with the fewest chosen papers so far, and there to the best score.
3. **30 from deep in the lists.** The Similar Articles lists take turns, in the order their papers were followed. Each gives its best text rank from below 20th place.
4. **15 random** papers from what is left.

For following, the 5 best scores go first. Then come 3 papers from the branches with the fewest followed papers, taking the best score in each. The last 2 are the best text ranks among papers that were chosen from the deep or random places. Ties between branches go by start paper ID, then similar, cited, citing.

## Services and failures

- Similar Articles come from PubMed. Citations come from Europe PMC, because it's free and needs no key.
- PubMed gets at most 3 requests a second, and Europe PMC gets one at a time.
- If a service answers "too many requests", the program waits and asks again, up to 10 times. That doesn't count as a failure (Claude's choice). It happened while checking the code, because cloud machines share an address.
- Each identical request is sent once and saved. A version may use a saved answer only after asking for that list itself, so the versions can't help each other.
- Every request is marked complete, empty, cut at 1,000 or failed. A list that is shorter than the service says it should be counts as failed. A failed request is tried twice more. If it still fails, every version that needs it is inconclusive. Lists cut at 1,000 are allowed and reported.
- Saved answers and abstracts stay out of the repository.

## What gets reported

- All four versions, whatever the result: papers listed, chosen and followed, requests, failures and time.
- How many different papers the four versions chose together.
- For each of the 8 papers in each version: when and how it was first listed, the round it was chosen, whether it was followed, its final place, and the first step where it was lost.
- How many of the 8 are in the final top 20. This is reported, but it isn't part of the pass mark.

## What each result means

| Result | Meaning | Next step, for approval |
|---|---|---|
| Version 3 chooses at least 7 of 8 | Pass. The plain trail works | Use version 3's rules, even if version 4 finds one more. One paper is too small a difference to pay for extra rules |
| Version 3 misses the mark, version 4 reaches it | The main version failed, and the split helped on this trail | Use version 4's rules, and report that they were the second choice |
| Both miss, and the lost papers or the papers leading to them were listed but passed over | Word matching picks the wrong papers | Repeat the test with the small model choosing |
| Both miss, and the lost papers were never listed although the papers leading to them were followed | The links don't reach them | Change the links |
| A needed list failed | Inconclusive for that version | Run it again when the service works |

If lost papers fall into both groups, the larger group decides, and a tie counts as passed over. If only version 4 is inconclusive, the result of version 3 still stands.

The pass mark of 7 of 8 within 600 is both designs' choice. The table of results is Claude's.

## What this test can't show

- **It can't show that the agent finds new things.** The 8 answers are known, and some rules were chosen after looking at this trail. Only Test B can show that.
- **It may fail even if the agent would work.** In the saved Similar Articles lists, not following Mao loses 3 of the 8 papers, and so does not following Hamey. One wrong pick can fail the test unless a citation leads around it. In the real agent, a model reads the abstracts before anything is followed. Here, only word matching decides.

## How the code was checked

- 30 tests that need no network pass.
- A full run of four rounds worked on 3 unrelated papers about bat echolocation (27502900, 34752625 and 25429017). It took 2 minutes and 179 requests. Repeating it from the saved answers gave identical results.
- Separate code, written from this plan with other libraries, gave the same ranks in all 16 ranking steps of that check. It also followed and chose the same papers in versions 3 and 4. Claude wrote both programs, so this is not an outside review.
- The known trail was not used to check the code.

## Left out

ChatGPT's review also asks for a side calculation of how the two older scoring rules would have changed the 150 papers. It wouldn't change any decision in the table above, and the log keeps everything needed to work it out later (Claude's choice).

## Source

1. Lucene BM25 defaults: https://lucene.apache.org/core/9_9_1/core/org/apache/lucene/search/similarities/BM25Similarity.html
