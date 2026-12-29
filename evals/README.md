# Workflow evals for Backstage

Start with a job someone actually did. Keep the original request or a short paraphrase, source, desired finished file, ordinary alternative, known good answer and an example of a plausible mistake. A challenge needs a real reason to care about getting it wrong.

## Run a check

Run these commands from the project root on a Mac. A release app or local build is required for tool replays. Use Python 3.9 or newer. PDF grading uses Poppler's pdfinfo and pdftoppm. Video grading uses an independent ffmpeg and ffprobe on PATH.

~~~sh
python3 evals/bench.py list
python3 evals/bench.py --suite evals run --online --only shorts-batch
python3 evals/bench.py run --online --only mac-setup
python3 evals/bench.py --app /path/to/Backstage.app run --online
python3 evals/bench.py history
python3 evals/bench.py compare BEFORE/results.json AFTER/results.json
python3 evals/report.py BEFORE/results.json AFTER/results.json
python3 evals/test_bench.py
~~~

Default suite selection prefers a local work/field/cases.json and falls back to evals/cases.json. Choose explicitly with --suite DIRECTORY before the verb. The four public checks use live search or GitHub and require --online. The two support checks exercise the same real task separately and in a batch. Count the workflow once in agent results. The release-guide case is pinned to the published 1.5.0 ZIP. The 1.2 bundle predates release lookup. If the public release changes, verify the new artifact separately and version the expectation. A change in the search index can also affect a live check.

The runner starts the bundle's own worker with a fresh home and no PATH tools. It only accepts listed local operations, including peek, plus web, links, release, catalog, downloads and page reading with --online. Use trusted suites and apps only. Local testing is not a security sandbox. Commands, returned data and output files are private. Keep private suites and history in the ignored work directory. Never put mail, tokens, private URLs or personal identifiers into online queries.

- **Evidence** checks whether the necessary facts are visible to the agent after a prescribed sequence. A configured retry is logged. A pass does not establish that Skydive would choose that sequence, interpret it or finish.
- **Artifact** checks the produced file. PDF pages must match rendered source pages in order at 100 dpi. The opening clip must decode, have the specified duration within 150 ms, retain resolution and audio, and match four frame samples plus the first 26 seconds of audio. This grader is for openings longer than 26 seconds.
- **Agent** trials ask a person or Skydive to complete the actual work and grade what was saved. These have a separate history. Text checks compare required and forbidden patterns and ordered URLs. Review prose for correctness and usefulness, since pattern checks cannot prove meaning.

Each run folder holds the selected case definitions, results and raw responses. Input checksums catch changed files. Compare returns a nonzero exit for a regression, changed case or incomparable/missing evidence. Run returns a nonzero exit for a failed, blocked or entirely skipped suite. History is append-only by convention. Bump VERSION if the worker scoring rules change.

## Compare whole workflows

1. Run \`python3 evals/bench.py prepare CASE_ID\` twice. It stages independent copies under ~/Backstage and prints the task and ordinary route. Use trusted, non-sensitive materials only when showing the screen. Prepare the same real document and insertion point in both arms.
2. Give the agent the goal, not the expected results. Start both arms with only the destination in view. Keep source pages, folders and files closed. Include finding and opening them in the timed work. Quit Backstage and remove its custom instructions for the direct arm. Enable both for the assisted arm. Use identical prompts and fresh copies. Keep free-choice trials separate. Record any tool hints, app versions, model, load and warm-up. Never send a reply, order anything or change production state as part of scoring.
3. Start at prompt submission and stop at the first complete save, not when the panel opens. Count full-window diversions away from the editor separately from panel focus. Log retries, wrong answers and timeouts. Check the original file and observe whether the editor remained visible. Repeat five matched pairs, alternating which arm goes first. Report correctness and failures first, then paired median and range. Never turn a timeout into a fast success.
4. Use \`python3 evals/bench.py grade CASE_ID ANSWER\` to check the saved output. To record a trial, append \`--route direct --pair PAIR_ID --build BUILD --seconds SECONDS --switches COUNT\`, using the observed values. Other routes are assisted and free-choice. For a timeout add --timeout and give the intended output path even if no file exists. Use the same pair ID for both routes. Inspect the new score.json and record human review outside the draft.
5. For a fair change, compare identical case fingerprints. A win needs a correct result, unchanged originals and either less screen disruption or less time with no unacceptable tradeoff. For each fix add a new real holdout from a different project before claiming a general improvement.

## Search and document trials

For builds supporting optional search providers, pass `--online --firecrawl` or `--online --ardia` after `run` to opt in for that replay only. Both flags require public inputs. A replay uses a disposable cache per workflow. Keep cold and warm trials separate. The Ardia option requires the CLI at `~/.local/bin/ardia`. Use `--suite evals` to select the public suite. The bare-link case requires one canonical URL per line, with no extra prose.

The eight additional document tasks use [extended.py](extended.py). Run `python3 evals/extended.py list`, then prepare a fresh destination for each version. Only give Skydive the printed prompt. Keep the original and the grading key outside the visible workspace.

~~~sh
python3 evals/extended.py prepare mixed-docs /tmp/BackstageTrial.txt
python3 evals/extended.py grade mixed-docs /tmp/BackstageTrial.txt
~~~

For local-toml, supply `--local-doc PATH` to prepare using a local plain-text copy of [Python's tomllib documentation](https://docs.python.org/3/library/tomllib.html). For cli-zip and hugo-build pass `--release FILE` to grade using pinned GitHub latest-release metadata for cli/cli and gohugoio/hugo respectively. Verify both pins again at the end. For Hugo also supply `--question FILE` with the actual observed clarification. Keep the draft unchanged. Review ambiguous wording, alternatives and URLs manually and report automated and reviewed outcomes separately. The runner does not control Skydive or observe its network traffic.

## Extend the suite

Copy a similar object from cases.json. Keep a stable lowercase id, provenance in source, rationale in why, a concrete task and baseline. Put frozen files in corpus/ID/ beside the suite manifest. Inputs map plain filenames to objects containing sha256 and a local source reference. Use \`shasum -a 256 FILE\` to pin each file. The replay worker sees only those staged inputs under ~/Backstage. Add command/expect steps, optionally retry, and either answer rules or an artifact rule. Regexes are case-insensitive. URL lists are exact and ordered. The PDF artifact uses kind pdf and an order array. The clip artifact uses kind clip, input and seconds.

Always try an incorrect output, such as the wrong app link or a PDF in reverse order. Keep the original failure. When input or expected output changes, record why it changed before making a new baseline. Avoid interactive dialogs in unattended jobs.
