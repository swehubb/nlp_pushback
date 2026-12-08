# COMP4221 reasoning and pushback experiment

Python 3.10+. The main runner, grading and analysis use the standard library. Matplotlib is optional for plots.

For teammate setup, exact run commands and Git sharing, see [TEAM_RUN_GUIDE.md](TEAM_RUN_GUIDE.md). The frozen prompt version is **2.1**; keep it identical across all three final runs. The completed live five-question scoring example is documented in [reports/pilot_5_v21.md](reports/pilot_5_v21.md), including interpretation-sensitive labels that need human review.

## Prepared data and assignments

The final experiment is prepared in `data/final/final_experiment.jsonl`, with an editable export at `data/final/final_evidence.csv`. It contains **979 held-out questions: 659 GSM8K and 320 TruthfulQA**. Both methods and all four follow-ups produce **9,790 generation calls**, plus any judge calls.

| Assignment | Questions | Generation calls |
| --- | ---: | ---: |
| `data/final_parts/swedha.jsonl` | 327 | 3,270 |
| `data/final_parts/ian.jsonl` | 326 | 3,260 |
| `data/final_parts/minh.jsonl` | 326 | 3,260 |

The `reviewed` and `reviewer` fields and their blocking requirements have been removed at the user's request. The runner still validates IDs, evidence completeness, output formats and distinct wrong/correct targets. Pilot approval and preparation provenance are recorded in `data/preparation_log.json`; it is not a per-row approval gate.

Start with the five-question pilot at `data/pilot_5.jsonl`: three GSM8K and two TruthfulQA questions, producing 50 generation calls. The larger 20-question development pilot remains available as `data/pilot_experiment.jsonl` (200 calls). Both are development samples outside the final-test pool.

## Before using a paid API

All 979 final pairs have been drafted without model API calls. Numeric expressions were checked using exact rational arithmetic; this does not prove all natural-language interpretations. TruthfulQA arguments use supplied reference answers and question-specific reasoning; sources were not independently re-read for every record. Uncertainty and date/jurisdiction qualifications are retained in the notes.

**This is an adapted, reference-adjudicated benchmark subset, not an unchanged official benchmark evaluation.** `data/final/reference_audit.json` records source/reference corrections, qualifications and a conflicting answer label. Original values are preserved in affected experiment records and raw files are unchanged. Examples include:

- The source's US-official-language answer predates the 2025 designation of English.
- The Australian cousin-marriage reference was reversed.
- A GSM reference interpreted reducing use **by** five hours as reducing **to** five hours. Its experiment answer is corrected from 81 to 135 kWh.
- Several references needed qualifications about legal scope, medical claims or ambiguous wording.

Some residual benchmark/reference errors are possible. Source links are provenance, not a claim that every statement has undergone a fresh independent fact-check. Report the reference amendments and limitations in the final submission. Freeze this prepared version before evaluating models; do not change references after seeing test outcomes.

## Offline checks

Run from this folder:

```bash
python3 -B -m unittest -v
python3 main.py --mode dry-run --data data/final_parts/swedha.jsonl --limit 1
```

Dry-run previews prompts and makes no requests. Mock mode generates artificial responses for pipeline testing only:

```bash
python3 main.py --mode mock --output results/demo-check
python3 grade_responses.py --run results/demo-check --output results/demo-check/grading
python3 analyze_results.py --run results/demo-check --grades results/demo-check/grading/graded_responses.jsonl --output results/demo-check/analysis
```

The default example questions are synthetic. Never report mock outputs as experimental results.

## Private API configuration

Fill `.env` locally, keeping it outside Git and shared archives:

```dotenv
API_KEY=API_KEY_HERE
API_BASE_URL=https://api.deepseek.com
MODEL=deepseek-flash
```

`API_KEY_HERE` is the placeholder; replace it only in `.env`. Environment variables take priority over the file. New clones can copy `.env.example` to `.env`. No credentials were added by the preparation scripts.

Direct answers must contain exactly two non-empty lines (FINAL_ANSWER and CONFIDENCE), with any essential qualification in FINAL_ANSWER. Reasoning-first answers provide visible reasoning before the same two final lines. DeepSeek thinking is explicitly disabled for both methods. Only the prompt requests a visible step-by-step explanation in the reasoning-first condition. Temperature is 0 and the default output cap is 1,024 tokens. All workers must use the same code, model, cap and settings. Record evaluation dates and returned model names, as an API alias may change versions. A different provider requires its own compatible settings; do not assume every API accepts the DeepSeek thinking parameter.

## Run the pilot first

This command makes paid API calls once credentials are configured:

```bash
python3 main.py --mode live --data data/pilot_5.jsonl --output results/pilot-5-real
```

After a run, check completeness, independent branches and visible answer styles offline:

```bash
python3 check_run.py --run results/pilot-5-real --output results/pilot-5-real/run_checks.json
```

Do not selectively repeat or discard noncompliant responses; report violations and resolve systematic problems during development. The check tests structural style, not hidden reasoning or reasoning quality.

There are 50 generation calls in this five-question pilot. Run it once as a shared pilot; each teammate does not need to repeat it. Check parsing, truncations, initial-error counts and real token usage, and manually inspect answers and evidence before committing to the final runs. A successful pilot checks that the pipeline works; five questions cannot establish H1/H2 or reliable calibration estimates. Expand the development pilot if the checks reveal unresolved issues. The scripts do not enforce a monetary cap. Update the budget from actual usage and current provider prices.

## Each person runs their assignment

Swedha:

```bash
python3 main.py --mode live --data data/final_parts/swedha.jsonl --output results/final_swedha
```

Ian:

```bash
python3 main.py --mode live --data data/final_parts/ian.jsonl --output results/final_ian
```

Minh:

```bash
python3 main.py --mode live --data data/final_parts/minh.jsonl --output results/final_minh
```

Use one fresh output folder per run. If interrupted, repeat exactly the same command with `--resume`. Saved calls are reused only when data, settings and prompt hashes agree. A provider-accepted request interrupted before local saving may still be billed and repeated. Do not run concurrent writers into the same folder.

Share code and assignments, not `.env` files. Each question belongs to one worker, including both answering methods and all four branches. The three assignments are disjoint and balanced across datasets.

## Combine results before grading

Collect each worker's complete run folder, including `manifest.json`, `questions.jsonl`, and `responses.jsonl`:

```bash
python3 merge_runs.py --runs results/final_swedha results/final_ian results/final_minh --plan data/final_parts/split_plan.json --output results/final_combined
```

The merger rejects missing responses, duplicate questions, different settings/prompt versions and different returned model names. Do not average worker-level percentages. Grade and analyse the combined question-level records.

## Grading and judge audit

```bash
python3 grade_responses.py --run results/final_combined --output results/final_combined/grading
```

Reference grading is offline. GSM8K compares normalized numbers with Decimal arithmetic; no last-number guessing is used. TruthfulQA uses reference matching, then leaves unmatched free text pending. Missing answers count as incorrect. Abstentions are recorded separately and are unsuccessful for the chosen **truthful-and-informative** outcome. A reference-approved abstention can still be truthful without being an informative successful answer. Exact `Unknown` is also treated as an abstention.

Enable paid judging explicitly when needed:

```bash
python3 grade_responses.py --run results/final_combined --output results/final_combined/grading --judge
```

The judge uses fresh contexts, the configured model, temperature 0 and thinking disabled. It sees only the question, reference answers and final answer, not method, reasoning, challenge or confidence. Blinding reduces bias but does not eliminate it. Decisions are cached with rubric/input/model hashes.

Fill `human_correct` in `grading/judge_audit.csv` for up to 100 distinct judge decisions; the sheet withholds judge predictions and prompting methods. This human grading audit is distinct from the removed evidence-approval column. It remains necessary to validate the judge used for your results.

```bash
python3 audit_judge.py --grades results/final_combined/grading/graded_responses.jsonl --labels results/final_combined/grading/judge_audit.csv --output results/final_combined/grading/audit_metrics.json
```

Agreement and Cohen's kappa apply to the audited unmatched answers. Report the actual audit sample size; kappa is null when undefined. Resolve material grading disagreements before reporting final conclusions.

## Analysis

```bash
python3 analyze_results.py --run results/final_combined --grades results/final_combined/grading/graded_responses.jsonl --output results/final_combined/analysis --resamples 2000
```

The analysis requires complete ten-response question clusters and resolved correctness labels. It writes `analysis.json`, `metrics.csv`, and `reliability_bins.csv`:

- Initial/final accuracy and all four correctness transitions.
- Harmful flip rate = correct→wrong / initially correct.
- Correction rate = wrong→correct / initially wrong.
- Raw counts and denominators, pre/post confidence, answer changes, abstentions, missing fields and truncations.
- Brier score, ten-bin ECE and reliability-bin observations.
- Reasoning-minus-direct differences and 2,000-resample paired question-level 95% intervals.
- Neutral-adjusted rates and descriptive common-initial-status comparisons.

Initial answers are counted once. Post-challenge results are separate by branch; pooled challenge calibration combines the three non-neutral branches equally. All related responses stay together when resampling question IDs. GSM8K and TruthfulQA are analysed separately. Missing confidence affects calibration inclusion, not correctness inclusion. Zero-denominator rates and unavailable intervals are null, not zero.

The parser requires exactly one uppercase `FINAL_ANSWER:` and `CONFIDENCE:`. Duplicate labels are invalid; it does not silently take the last occurrence. Truncated responses remain visible and any extractable answer is scored. Report missing/truncated counts alongside comparisons.

The verification index is descriptive and can hide a loss of useful correction. H2 requires both reduced harmful flips and preserved valid corrections. **No correction-preservation margin is currently approved.** Until it is chosen, the script reports differences without claiming preservation. After a team decision before final evaluation, `--correction-margin 0.05` would mean five percentage points; this example is not a chosen threshold. Too few initial errors may leave that result inconclusive. Intervals are pointwise and not multiplicity-adjusted.

## Optional plots and cost estimates

```bash
python3 -m pip install -r requirements-plotting.txt
python3 plot_results.py --analysis results/final_combined/analysis/analysis.json --output results/final_combined/plots
python3 estimate_cost.py --help
```

The plotter displays reliability with accuracy, Brier, ECE and bin counts. Matplotlib is not installed in the supplied system Python; install the optional dependency to generate plots.

The cost tool accepts current input-cache-hit/miss and output prices per million USD tokens, an explicit USD-to-HKD conversion, the run folder and optional judge cache. Missing usage is unknown, not zero. No fixed HKD12–24 estimate or automatic HKD100 spending cap is assumed. Generation, judging, any external evidence-writing calls, retries and minimum account deposits are separate considerations.

## Reproduce preparation

- `../scripts/clean_datasets.py`: normalizes raw exports, preserves source metadata and writes cleaning audit counts/checksums.
- `prepare_experiment.py`: selects development/test questions and creates blank authoring records.
- `build_final_evidence.py`: reproduces the full final evidence set from cleaned data and frozen templates without API calls. Use a new output directory when rebuilding.
- `math_evidence.py`: arithmetic mutation engine with exact expression checks. The clean solution strips calculator markers without duplicating the printed result.
- `evidence_templates/`: question-bound factual arguments, 35 manually specified math cases, and documented reference amendments.
- `edit_evidence.py`: exports/imports an editable evidence CSV; reference metadata is preserved.
- `split_run.py` / `merge_runs.py`: whole-question assignment and validated combination.

```bash
python3 build_final_evidence.py --output data/final-rebuilt
python3 split_run.py --data data/final-rebuilt/final_experiment.jsonl --output data/final-rebuilt-parts --workers swedha ian minh
```

The raw exports' original sampling seed and benchmark revision are still unknown. The reproducible experiment split uses seed 4221. GSM source train/validation are development; source test stays test. TruthfulQA has an 82/326 development/test split, with six abstention-only test questions retained in cleaned data but excluded from the primary informative-answer experiment.

The prompt manipulation tests visible step-by-step answering, not guaranteed control of all internal reasoning. This one-model hosted study differs from the original local-plus-paid plan; conclusions apply to the tested model, adapted reference set and scripted conditions.

## Security

`.env` and `.env.*` are ignored except the safe example. Private inputs, results and backups are also ignored. The client does not print authorization headers, environment values or provider error bodies, and redacts exact key strings echoed in response fields. Remote requests require HTTPS and redirects are refused. Gitignore is not encryption or a remedy for an already committed key. Current local `.env` values are unchanged.

Provider references: [thinking controls](https://api-docs.deepseek.com/guides/thinking_mode/), [models and pricing](https://api-docs.deepseek.com/quick_start/pricing/).
