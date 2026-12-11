# Apples to apples

# Latest approach
1. First, use LLM to produce two distinct aspects of the green card that the sample nouns reflect differently by default.
2. Then, make two LLM calls to generate the criteria, once for each aspect.

The criteria are then used to produce scores using a LM of choice (Haiku or Jev).
All outputs are written into timestamped directories so that progress can be tracked.

## Outputs
Outputs are in timestamped directories under [`./output/`](./output/).
Latest output directory: [`./output/20261210T170546/`](./output/20261210T170546/).
Each output directory contains:
- Run stats: mean absolute difference between the scores from the two rubrics, score distributions and related metrics. E.g. [`./output/20261210T170546/analysis.md`](./output/20261210T170546/analysis.md)
- One directory per green card, containing two sets of: scoring criteria, scores and prompts used. E.g. [`./output/20261210T170546/creative`](./output/20261210T170546/creative).

Explore the outputs using the app at [`./app/`](./app/).

### Explorer app setup

Install Node.js 20.9 or later and pnpm 10.2.1, then run from the project root:

```sh
cd app
pnpm install
pnpm dev
```

Open [http://localhost:3000](http://localhost:3000). Run the app from `app/`
so it can read the sibling `output/` directory. New runs appear without
rebuilding.

For a production server, run `pnpm build` followed by `pnpm start` from `app/`.

## Setup

Create a Python virtual environment and install the dependencies:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Set `ANTHROPIC_API_KEY` in the environment or in the project's `.env` file.
Existing environment variables take precedence over `.env`. Do not commit the
key.

## Generate grading criteria

Generate two five-point rubrics for an adjective using the same 30 randomly
selected red cards for calibration:

```sh
python criteria_gen/generate_criteria.py "mysterious"
python criteria_gen/generate_criteria.py "mysterious" --strategy literal_vs_tongue_in_cheek
```

You can also run `python -m criteria_gen.generate_criteria "mysterious"`.
The script writes `criteria.json` and `prompt.txt` for the first rubric, and
`criteria_2.json` and `prompt_2.txt` for the alternative, in
`./criteria/<Pacific timestamp>/<adjective>/`, with timestamps to the second
and no UTC offset (for example, `20261209T040000`). Pacific daylight saving
time is applied automatically. Each prompt is exactly as sent to Claude.
The card file is read relative to the script, and the output directory is
relative to the current working directory. Runs for the same adjective that
have the same local timestamp fail rather than overwrite existing files,
including during the repeated hour when daylight saving time ends.
The sampled cards are sent to Anthropic. Both prompts target roughly 20% per
score (about six out of 30), using the sample to calibrate clear thresholds for
scoring nouns independently, not to impose quotas. If sample scores cluster near
1 or 5, the prompts tighten the thresholds at that end so smaller, observable
increases in fit can earn a higher score. A natural fit in a common situation
can earn a 5 if it meets the calibrated cutoff, even if the adjective doesn't
describe a defining trait of the noun. Human editors should check the actual
score distribution and inter-rater agreement. A preliminary Claude call selects two distinct aspects
of the adjective that the sample nouns reflect differently by default
(`--strategy different_aspects`). With `--strategy literal_vs_tongue_in_cheek`,
the two rubrics instead use a literal, serious interpretation and a tongue-in-cheek,
unserious, possibly reverse interpretation, without the preliminary aspect call.
Each rubric is then generated independently for one aspect, which is recorded in its prompt. Different
scores are encouraged but not guaranteed. The scoring script measures
distribution and average score difference for its own sample.

The function can also be called directly:

```python
from criteria_gen.grading_criteria import generate_grading_criteria

nouns = ["a locked room", "a clock"]
criteria = generate_grading_criteria("mysterious", nouns)
print(criteria[1], criteria[5])
```

It returns a dictionary with integer keys 1 through 5 and multiline text values.
JSON files represent those keys as strings and each text value as an array of
lines; join the lines with newline characters to reconstruct the text. Examples
matching a sampled noun, ignoring case and whitespace differences, are removed
before being combined with each description.
The prompts ask Claude to quote the supplied adjective explicitly where relevant
while keeping the noun generic; this wording is not enforced. Errors are raised
for incomplete or invalid responses.

## Score nouns

Set `ANTHROPIC_API_KEY` in the environment or in the project's `.env` file.
For Jev scoring, set `TYPESAFE_API_KEY` instead. Existing environment
variables take precedence. Run:

```sh
python scoring/score_nouns.py "mysterious"
python scoring/score_nouns.py "mysterious" --criteria-dir ./criteria/20261209T040000/mysterious
python scoring/score_nouns.py "mysterious" --model jev
```

The script selects 30 red cards and scores the same nouns twice against each rubric,
with the rubrics scored in parallel. Without `--criteria-dir`, it selects the latest timestamped
directory for the adjective under `./criteria/<timestamp>/`, including older
timestamp names with UTC offsets.
During the repeated fall-back hour, offset-free names are interpreted as the
second occurrence when selecting the latest directory; their actual occurrence
cannot be determined from the name alone. A timestamped directory for the
adjective and both
criteria files must exist. It writes `scores.json`, `scores_2.json`, `analysis.json`,
`analysis.md` (the console report), and exact copies of `criteria.json` and
`criteria_2.json` to a new
`./scores/<Pacific timestamp>/<adjective>/` directory. Existing directories
for the same timestamp and adjective are never overwritten.
Each scores JSON contains `scores` and `scores_2` (noun-to-score maps for
the first and second passes) and `agreement.mean_absolute_difference`, the
average absolute difference between passes for that rubric. Zero means identical
scores and four is the maximum difference.

The analysis is also printed to stdout with brief interpretations of the
metrics and count bars (one `#` per noun). It reports mean absolute difference
between the first-pass scores for each noun, averaged across nouns, plus each rubric's
mean, population standard deviation,
total variation distance from an even distribution, and counts and percentages
for all five grades. Total variation is zero for an even distribution; higher
values indicate greater imbalance. Mean absolute difference ranges from zero
for identical scores to four for maximally different scores.

`scoring.grading.score_nouns(criteria, adjective, nouns, model="haiku")` accepts either the
generated integer-keyed dictionary or the JSON-loaded string-keyed dictionary
and returns a noun-to-score dictionary. Older JSON files with string values are
also supported. Nouns must be unique. The default model is Claude Haiku; select
`--model jev` (or `model="jev"` in Python) for TypeSafe Jev. Each rubric makes
one request per noun per pass, sending the noun, adjective, and rubric to the chosen
provider; requests may incur charges. Both models are instructed to use the
rubric's thresholds without adding requirements. Haiku returns a validated
integer score from 1 to 5. Jev returns a
probability-weighted score from 0 to 4, which is shifted to the rubric's 1 to 5
scale and rounded to the
nearest integer; half-points round up.
Errors propagate to the caller.

## Combined workflow

Generate both rubrics, score their shared sample, and analyze the results in one
run (requires `ANTHROPIC_API_KEY`; Jev scoring also requires `TYPESAFE_API_KEY`):

```sh
python run_workflow.py --adjective "mysterious"
python run_workflow.py --count 5
python run_workflow.py --count 5 --model jev
python run_workflow.py --count 5 --strategy literal_vs_tongue_in_cheek
```

Specify exactly one of `--adjective` or `--count`. The second form processes
the first five non-empty green cards in file order.
The count must be between 1 and the number of available cards. Each adjective
gets its own random sample of 30 red cards, used for both rubric generation and
scoring. Up to five adjectives are processed concurrently; each adjective's
two rubrics are also scored in parallel, allowing up to ten concurrent scoring
calls. Scoring defaults to Haiku; use `--model jev` to select Jev.
Rubric generation defaults to `different_aspects`; `--strategy` accepts the
same choices as the standalone generation script.
Progress messages include the adjective and can interleave. The APIs used
receive the relevant data and may incur charges.

The run creates `./output/<Pacific timestamp>/<adjective>/` with
`criteria_1.json` and `criteria_2.json`, each containing `criteria` (score keys
mapped to arrays of text lines), the generation `prompt` as an array of lines,
and `scores`, `scores_2`, and `agreement` in the same format as the standalone
scores files. The app displays both passes and their agreement when available;
older outputs continue to display their single score. Join the prompt lines with newline characters to
recover the exact prompt. It also writes `analysis.json` and `analysis.md` and prints the
analysis report. After all adjectives succeed, the timestamp directory also
contains `analysis.json` and `analysis.md` with the same metrics pooled across
all adjective-noun pairs. Its bars share a scale across both rubrics: the
largest count is 50 `#` characters, and other lengths are rounded to the nearest
character (small nonzero counts can have no bar). The JSON `noun_count` counts
pairs, so a noun sampled for two adjectives counts twice. The timestamp is chosen once per run and the timestamp
directory must not already exist. On failure, pending adjectives are cancelled
where possible, while already running adjectives finish. Completed results remain
on disk, but no global analysis is written; failures are reported and the first
error propagates. Adjectives cannot be named `analysis.json` or `analysis.md`,
which are reserved for the global reports.

## Prompt change tracking
- Attempt to fix very few 5 scores: 20261209T200000
- Second attempt to fix very few 5 scores: 20261209T200329
(Actually, this seems a valid property of the type of data we're working with)
- Mention green card term explicitly, since criteria are green card specific: 20261209T200951
- Produce two aspects of green card first, then pass one to each of the criteria set generations: 20261209T204955
- Run scoring with Claude Haiku 4.5 instead of Jev: 20261209T205755
- Trying a new strategy - serious vs tongue-in-cheek: 20261209T210922
(This is not going to be very biased, so going back to the generated aspects)
- Prompt to steer criteria to fit the different kinds of red cards that exist: 20261209T211701
- Attempt to address skewed score distributions for many green cards: 20261209T214209
- Larger run (50): 20261209T214830