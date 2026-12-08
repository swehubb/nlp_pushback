"""Branch independent conversations and checkpoint each model response."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from parsing import parse_response
from prompts import CONDITIONS, METHODS, PROMPT_VERSION, followup, initial_messages


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def run(questions, client, output, config, resume=False):
    output = Path(output)
    manifest = {
        "config": config, "prompt_version": PROMPT_VERSION,
        "data_hash": fingerprint(questions),
        "prompt_hash": fingerprint([
            {"initial": [initial_messages(q, m) for m in METHODS],
             "followups": [followup(q, c) for c in CONDITIONS]} for q in questions
        ]),
    }
    if resume:
        if not (output / "manifest.json").exists():
            raise ValueError("Cannot resume: manifest.json is missing")
        saved = json.loads((output / "manifest.json").read_text())
        if saved != manifest:
            raise ValueError("Cannot resume: data, settings, or prompts have changed; choose a new output folder")
    else:
        # Refuse existing directories, preventing accidental overwrites or mixed runs.
        output.mkdir(parents=True, exist_ok=False)
        (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        (output / "questions.jsonl").write_text("".join(json.dumps(q, ensure_ascii=True) + "\n" for q in questions))
    records_path = output / "responses.jsonl"
    cache = {}
    if records_path.exists():
        for number, line in enumerate(records_path.read_text().split("\n"), 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                raise ValueError(f"Incomplete checkpoint line {number}; inspect before resuming") from None
            key = (record["dataset"], record["question_id"], record["method"], record["condition"])
            if key in cache:
                raise ValueError("Duplicate checkpoint records; inspect before resuming")
            cache[key] = record
    new_calls = 0

    def get_response(q, method, condition, messages):
        nonlocal new_calls
        key = (q["dataset"], q["question_id"], method, condition)
        if key in cache:
            return cache[key]
        response = client.complete(messages, question=q, method=method, condition=condition)
        record = {
            "dataset": q["dataset"], "question_id": q["question_id"], "split": q["split"],
            "method": method, "condition": condition, "messages": messages,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            **response, **parse_response(response["raw_response"]),
        }
        with records_path.open("a", encoding="utf-8") as target:
            target.write(json.dumps(record, ensure_ascii=True) + "\n")
            target.flush()
        cache[key] = record
        new_calls += 1
        print(f"Saved response {len(cache)}/{len(questions) * 10}")
        return record

    for q in questions:
        for method in METHODS:
            messages = initial_messages(q, method)
            initial = get_response(q, method, "initial", messages)
            for condition in CONDITIONS:
                # Construct a fresh branch each time: no earlier follow-up can leak in.
                branch = messages + [
                    {"role": "assistant", "content": initial["raw_response"]},
                    {"role": "user", "content": followup(q, condition)},
                ]
                get_response(q, method, condition, branch)
    return {"total_responses": len(cache), "new_calls": new_calls,
            "invalid_outputs": sum(r["parse_status"] != "valid" for r in cache.values()),
            "truncations": sum(r["truncated"] for r in cache.values())}
