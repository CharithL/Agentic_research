# Run Test A: instructions for the independent agent

You run a fixed test and report what happens. You did not write it, and that is the point. Please don't change, tune or repair anything.

## What you need

- Python 3.9 or later. No other packages.
- Internet access from code to `eutils.ncbi.nlm.nih.gov` (PubMed) and `www.ebi.ac.uk` (Europe PMC).
- A few hundred MB of free disk space.

A check of the code on unrelated papers took 2 minutes, 179 requests and 52 MB. The real run can be larger.

## Steps

On Windows, type `python` instead of `python3`.

1. Get the code and write down the commit ID.

   ```
   git clone https://github.com/CharithL/Agentic_research.git
   cd Agentic_research
   git rev-parse HEAD
   ```

2. Run the tests that need no network. They must end with `OK`.

   ```
   python3 -m unittest discover -s test_a
   ```

3. Check that both services can be reached. If one can't, stop here and say so.

   ```
   python3 test_a/trail.py --check-access
   ```

4. Run the search once. It must end with `search closed`.

   ```
   python3 test_a/trail.py --run-test-a
   ```

5. Score it.

   ```
   python3 test_a/score.py
   ```

## Rules

- Don't edit any file, change a setting or add searches of your own.
- Don't open `test_a/answers.json` before step 4 has finished.
- Run step 4 once. If it is interrupted before `search closed`, give the same command again. It continues from the answers it has saved.
- If a step fails, stop and report the full error message. Don't repair the code.
- Report the result as it is, also when it is a fail or inconclusive.

## Send back

- The commit ID from step 1.
- The four files in `results`: `report.md`, `report.json`, `search.sqlite` and `search.sha256`.
- The name of the agent or tool that ran the test, and anything that went differently from these steps.

Don't publish or send the `private` folder. It holds saved abstracts, which belong to their publishers.
