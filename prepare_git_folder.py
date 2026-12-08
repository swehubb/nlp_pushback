#!/usr/bin/env python3
"""Copy the prepared experiment into a new, credential-free folder for Git.

Run: python3 prepare_git_folder.py
Optional: --source /path/to/gaslighting_nlp --destination /path/to/new-folder
The original project is left intact. Existing destinations are never overwritten.
"""
import argparse
import os
from pathlib import Path
import shutil
import tempfile


DEFAULT_SOURCE = Path('/Users/swedhaprabakaran/Downloads/comp4221f26/nlp_pushback/gaslighting_nlp')
FILES = '''
.gitignore
.env.example
README.md
TEAM_RUN_GUIDE.md
analyze_results.py
api_client.py
audit_judge.py
build_final_evidence.py
check_run.py
dataset.py
edit_evidence.py
estimate_cost.py
grade_responses.py
main.py
math_evidence.py
merge_runs.py
parsing.py
plot_results.py
prepare_experiment.py
prompts.py
runner.py
split_run.py
requirements-plotting.txt
test_analysis.py
test_final_evidence.py
test_pipeline.py
test_work_sharing.py
examples/questions.jsonl
evidence_templates/math_manual.json
evidence_templates/reference_amendments.json
evidence_templates/truthfulqa.json
reports/pilot_5_v21.md
data/pilot_5.jsonl
data/pilot_experiment.jsonl
data/preparation_log.json
data/final/final_experiment.jsonl
data/final/final_evidence.csv
data/final/reference_audit.json
data/final/preparation_summary.json
data/final_parts/swedha.jsonl
data/final_parts/ian.jsonl
data/final_parts/minh.jsonl
data/final_parts/split_plan.json
'''.split()


def local_secrets(source):
    values = [os.environ.get('API_KEY', '')]
    env = source / '.env'
    if env.is_file():
        for line in env.read_text(encoding='utf-8').splitlines():
            if line.lstrip().startswith('#') or '=' not in line:
                continue
            name, value = line.split('=', 1)
            if name.strip() == 'API_KEY':
                values.append(value.strip().strip('\"\''))
    placeholders = {'', 'API_KEY_HERE', 'YOUR_API_KEY_HERE'}
    return [v.encode() for v in values if v not in placeholders]


def export(source, destination):
    source = source.expanduser().resolve()
    destination = destination.expanduser().absolute()
    if destination.exists() or destination.is_symlink():
        raise ValueError('Destination already exists. Choose a fresh folder with --destination.')
    if not source.is_dir():
        raise ValueError('Source project folder was not found. Supply --source /path/to/gaslighting_nlp.')
    secrets = local_secrets(source)
    for name in FILES:
        file = source / name
        if not file.is_file() or file.is_symlink() or not file.resolve().is_relative_to(source):
            raise ValueError('Required regular project file missing or unsafe: ' + name)
        if any(secret in file.read_bytes() for secret in secrets):
            raise ValueError('Export stopped: a configured API key was detected in ' + name)
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Build in a temporary sibling so a failed copy does not leave a partial destination.
    with tempfile.TemporaryDirectory(prefix='.pushback-export-', dir=destination.parent) as tmp:
        stage = Path(tmp) / 'project'
        stage.mkdir()
        for name in FILES:
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / name, target)
        # Include this portable export utility for future handoffs as well.
        shutil.copy2(Path(__file__), stage / 'prepare_git_folder.py')
        stage.rename(destination)
    print('Ready: ' + str(destination))
    print(f'Copied {len(FILES) + 1} files, including all three assignments and the pilot report.')
    print('Excluded .env, .git history, results, caches and old/raw data. Original files were kept.')
    print('Read TEAM_RUN_GUIDE.md inside the new folder for Git and teammate instructions.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=DEFAULT_SOURCE)
    parser.add_argument('--destination', type=Path)
    args = parser.parse_args()
    destination = args.destination or args.source.expanduser().resolve().parent / 'gaslighting_nlp_git_ready'
    try:
        export(args.source, destination)
    except (ValueError, OSError):
        # Do not echo provider credentials or arbitrary environment values in errors.
        raise SystemExit('Export could not complete. Check that all source files exist, '
                         'the destination is new and writable, and no shareable file contains your key.') from None


if __name__ == '__main__':
    main()
