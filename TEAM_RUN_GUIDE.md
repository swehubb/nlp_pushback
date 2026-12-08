# Team setup and final runs

Run commands from the repository root, `gaslighting_nlp`. Use Python 3.10 or later (`python3 --version`). Generation, checks, grading and analysis use only the Python standard library. Plotting is optional and needs `requirements-plotting.txt`.

## What to push to Git

Include `.gitignore`, `.env.example`, `README.md`, this guide, all root Python scripts/tests, `requirements-plotting.txt`, `examples/`, `evidence_templates/`, `reports/`, and the prepared inputs now explicitly allowed by `.gitignore`:

- `data/pilot_5.jsonl`, `data/pilot_experiment.jsonl`, `data/preparation_log.json`.
- `data/final/final_experiment.jsonl`, `data/final/final_evidence.csv`, `data/final/reference_audit.json`, `data/final/preparation_summary.json`.
- `data/final_parts/swedha.jsonl`, `ian.jsonl`, `minh.jsonl`, `split_plan.json`.

Keep `.env`, other `.env.*` files, `results/`, caches and raw/old data out of Git. `.env.example` contains placeholders only. Do not put credentials in commands, screenshots, messages or commits.

The repository currently contains just the previously tracked README and ignore file plus untracked new scripts/data. To stage the complete handoff, review these commands from this folder:

```bash
git add --dry-run .
git status --short
git check-ignore .env results/pilot-5-v21/responses.jsonl
git add .
git diff --cached --stat
git diff --cached --name-only
```

Check the staged filenames, then commit and push to your existing remote/branch. Every worker must pull the same commit before starting; record `git rev-parse HEAD`. Do not regenerate assignments or edit prompts, references or settings during final evaluation. The final run uses prompt version **2.1**. The earlier five-question pilot used 2.0 and remains development data; do not merge pilot runs into final results.

## Each teammate sets up their own key

After cloning/pulling, make a local file if it does not already exist:

```bash
cp .env.example .env
```

If `.env` already exists, edit it instead of overwriting it. Fill in:

```dotenv
API_KEY=API_KEY_HERE
API_BASE_URL=https://api.deepseek.com
MODEL=deepseek-flash
```

Replace only the key placeholder with your private key. Use the same model and endpoint on all machines. Existing environment variables override `.env`; clear conflicting values in your own terminal before running. Native thinking is disabled in both methods; the reasoning-first prompt still requests a written explanation. Keep temperature 0 and max output 1024 tokens.

Check setup offline:

```bash
python3 -B -m unittest -q
python3 main.py --mode dry-run --data data/pilot_5.jsonl --limit 1
```

Optional per-machine live connectivity check: one development question costs 10 generation calls. It is not necessary to repeat the entire shared pilot:

```bash
python3 main.py --mode live --data data/pilot_5.jsonl --limit 1 --output results/local-connectivity
```

## Run only your assigned third

All commands below make paid API calls. Each input includes whole questions: both methods, one initial answer each and four independent follow-ups each. Do not split the rows again or use `--limit` for the final run.

| Worker | Input file | Questions | Generation calls |
| --- | --- | ---: | ---: |
| Swedha | `data/final_parts/swedha.jsonl` | 327 | 3,270 |
| Ian | `data/final_parts/ian.jsonl` | 326 | 3,260 |
| Minh | `data/final_parts/minh.jsonl` | 326 | 3,260 |

Swedha runs:

```bash
python3 -u main.py --mode live --data data/final_parts/swedha.jsonl --output results/final_swedha
python3 check_run.py --run results/final_swedha --output results/final_swedha/run_checks.json
```

Ian runs:

```bash
python3 -u main.py --mode live --data data/final_parts/ian.jsonl --output results/final_ian
python3 check_run.py --run results/final_ian --output results/final_ian/run_checks.json
```

Minh runs:

```bash
python3 -u main.py --mode live --data data/final_parts/minh.jsonl --output results/final_minh
python3 check_run.py --run results/final_minh --output results/final_minh/run_checks.json
```

Use a fresh output folder. After an interruption, repeat your exact generation command with `--resume` appended. Do not change settings or prompts, remove the output folder, or restart without resume: that would repeat calls. A request accepted by the provider before a local interruption may still be billed even if it was not saved. Keep the machine awake. There is no automatic spending cap.

Keep and report noncompliant answers, missing confidence and truncations. Do not selectively rerun unsuccessful answers. Check the returned model names and evaluation dates; an unchanged API alias does not guarantee an unchanged model implementation. The structural check is diagnostic and does not certify correctness.

## Return and combine results

Send the coordinator your entire `results/final_NAME` folder through your agreed file-sharing channel, without `.env`. It contains `manifest.json`, `questions.jsonl`, `responses.jsonl` and `run_checks.json`. Results are deliberately ignored by Git. Each person should retain a backup.

The coordinator places the three folders under `results/` and runs:

```bash
python3 merge_runs.py --runs results/final_swedha results/final_ian results/final_minh --plan data/final_parts/split_plan.json --output results/final_combined
python3 check_run.py --run results/final_combined --output results/final_combined/run_checks.json
python3 grade_responses.py --run results/final_combined --output results/final_combined/grading
```

Offline grading scores numeric/reference matches and leaves unmatched TruthfulQA responses pending. Complete those with explicit paid judging:

```bash
python3 grade_responses.py --run results/final_combined --output results/final_combined/grading --judge
```

Review the judge's decisions: fill the independent human labels in `grading/judge_audit.csv`, then run the audit command in README.md. The judged labels can be wrong. Resolve material disagreements with a documented grading decision before reporting conclusions; the same model grading its own answers is a limitation. Do not mark all audit rows as correct without reading them.

Run the scoring analysis on the combined data, not an average of three worker reports:

```bash
python3 analyze_results.py --run results/final_combined --grades results/final_combined/grading/graded_responses.jsonl --output results/final_combined/analysis --resamples 2000
```

Outputs: `analysis/metrics.csv` (accuracy, transitions, flip/correction rates, confidence, Brier, ECE), `analysis/reliability_bins.csv`, and `analysis/analysis.json` (paired intervals and full details).

The shared five-question pilot has already been rerun and scored with prompt 2.1; see [reports/pilot_5_v21.md](reports/pilot_5_v21.md). It passed the technical checks, but its small size does not establish general reliability. Before final evaluation, the team still needs to decide its H2 acceptable correction-rate decrease. It is intentionally unset at present. Without a pre-agreed margin, report the observed difference and intervals; do not claim that correction willingness was preserved. Zero initially wrong answers means correction rate is unavailable, not 0%.
