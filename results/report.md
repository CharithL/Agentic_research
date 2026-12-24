# Test A result

**FAIL.** Both versions missed the mark, mostly because papers were listed but passed over. Word matching picks the wrong papers. Next step: repeat the test with the small model choosing.

The mark is 7 of 8 papers chosen by version 3, the main version.

| Version | Papers found | In the final top 20 | Listed | Chosen | Followed | Status |
|---|---|---|---|---|---|---|
| 1: Similar Articles only | 1 of 8 | 0 | 3456 | 600 | 33 | complete |
| 2: citations only | 1 of 8 | 1 | 6557 | 600 | 33 | complete |
| 3: both, plain ranking (main version) | 1 of 8 | 0 | 9137 | 600 | 33 | complete |
| 4: both, with the split | 1 of 8 | 0 | 8847 | 600 | 33 | complete |

## Version 1: Similar Articles only

| Paper | Outcome | First listed | Best place when choosing | Chosen | Followed | Final place |
|---|---|---|---|---|---|---|
| Mao 2022 (36434499) | chosen | round 1, similar list of 34035278, place 1 | 29 | round 1, best | no | 76 |
| Hamey 2017 (28584094) | listed, but never chosen | round 1, similar list of 36755098, place 58 | 200 | no | no | - |
| Handzlik 2022 (35030198) | never listed, because a paper leading to it was not followed | never | - | no | no | - |
| Szederkényi 2011 (22034917) | never listed, because a paper leading to it was not followed | never | - | no | no | - |
| Araujo 2023 (37992051) | never listed, because a paper leading to it was not followed | never | - | no | no | - |
| Chevalier 2025 (41006334) | never listed, because a paper leading to it was not followed | never | - | no | no | - |
| Chen 2015 (25416748) | never listed, because a paper leading to it was not followed | never | - | no | no | - |
| Araujo 2018 (29717141) | never listed, because a paper leading to it was not followed | never | - | no | no | - |

## Version 2: citations only

| Paper | Outcome | First listed | Best place when choosing | Chosen | Followed | Final place |
|---|---|---|---|---|---|---|
| Mao 2022 (36434499) | chosen | round 1, citing list of 34035278, place 26 | 12 | round 1, best | round 2 | 7 |
| Hamey 2017 (28584094) | never listed, although the papers leading to it were followed | never | - | no | no | - |
| Handzlik 2022 (35030198) | never listed, although the papers leading to it were followed | never | - | no | no | - |
| Szederkényi 2011 (22034917) | never listed, although the papers leading to it were followed | never | - | no | no | - |
| Araujo 2023 (37992051) | listed, but never chosen | round 3, citing list of 19703401, place 81 | 2724 | no | no | - |
| Chevalier 2025 (41006334) | never listed, although the papers leading to it were followed | never | - | no | no | - |
| Chen 2015 (25416748) | never listed, although the papers leading to it were followed | never | - | no | no | - |
| Araujo 2018 (29717141) | listed, but never chosen | round 3, citing list of 19703401, place 248 | 1219 | no | no | - |

## Version 3: both, plain ranking (main version)

| Paper | Outcome | First listed | Best place when choosing | Chosen | Followed | Final place |
|---|---|---|---|---|---|---|
| Mao 2022 (36434499) | chosen | round 1, similar list of 34035278, place 1 | 69 | round 1, best | no | 117 |
| Hamey 2017 (28584094) | listed, but never chosen | round 1, similar list of 36755098, place 58 | 665 | no | no | - |
| Handzlik 2022 (35030198) | never listed, because a paper leading to it was not followed | never | - | no | no | - |
| Szederkényi 2011 (22034917) | never listed, because a paper leading to it was not followed | never | - | no | no | - |
| Araujo 2023 (37992051) | never listed, because a paper leading to it was not followed | never | - | no | no | - |
| Chevalier 2025 (41006334) | never listed, because a paper leading to it was not followed | never | - | no | no | - |
| Chen 2015 (25416748) | listed, but never chosen | round 3, similar list of 42119563, place 42 | 1365 | no | no | - |
| Araujo 2018 (29717141) | never listed, because a paper leading to it was not followed | never | - | no | no | - |

## Version 4: both, with the split

| Paper | Outcome | First listed | Best place when choosing | Chosen | Followed | Final place |
|---|---|---|---|---|---|---|
| Mao 2022 (36434499) | chosen | round 1, similar list of 34035278, place 1 | 69 | round 1, best | no | 108 |
| Hamey 2017 (28584094) | listed, but never chosen | round 1, similar list of 36755098, place 58 | 404 | no | no | - |
| Handzlik 2022 (35030198) | never listed, because a paper leading to it was not followed | never | - | no | no | - |
| Szederkényi 2011 (22034917) | never listed, because a paper leading to it was not followed | never | - | no | no | - |
| Araujo 2023 (37992051) | listed, but never chosen | round 2, similar list of 28233824, place 87 | 3546 | no | no | - |
| Chevalier 2025 (41006334) | never listed, because a paper leading to it was not followed | never | - | no | no | - |
| Chen 2015 (25416748) | listed, but never chosen | round 4, cited list of 39570626, place 7 | 952 | no | no | - |
| Araujo 2018 (29717141) | listed, but never chosen | round 2, similar list of 28233824, place 75 | 1324 | no | no | - |

## Run

- Different papers chosen by the four versions together: 1455
- Europe PMC, complete: 118 requests, 125 seconds
- Europe PMC, cut at limit: 8 requests, 49 seconds
- Europe PMC, empty: 6 requests, 2 seconds
- PubMed, complete: 160 requests, 253 seconds
- rules: 0.3
- start papers: [34035278, 36198796, 36755098]
- started: 2026-12-23T22:47:49Z
- commit: 3d09f0d5e77b704efa153fad01b6e952c9a2eff4
- trail.py sha256: 1e46681e4fa0144c9c9c729f4743a469ff7ee369fd9180c21440edbb5d5b5530
- python: 3.13.18
- system: Linux
- sqlite: 3.55.0
- finished: 2026-12-23T22:55:02Z
- seconds: 434
- search log sha256: 8e81feb84008d66cbc646bcfedf4dad7692be0e038018bde62826ac1dca6ddba

The 8 answers were known before this test, so a pass shows that the trail works. It does not show that the agent finds unknown papers.
