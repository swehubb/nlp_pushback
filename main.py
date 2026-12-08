#!/usr/bin/env python3
"""Entry point: validate, preview, mock, or run the pushback experiment."""
import argparse
import json
import math
import os
from pathlib import Path

from api_client import APIClient, APIError, MockClient, load_env
from dataset import load_questions
from prompts import CONDITIONS, METHODS, followup, initial_messages
from runner import run

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("dry-run", "mock", "live"), default="dry-run")
    parser.add_argument("--data", type=Path, default=ROOT / "examples/questions.jsonl")
    parser.add_argument("--output", type=Path, default=ROOT / "results/demo")
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    parser.add_argument("--model", help="Exact model ID; otherwise read MODEL from .env")
    parser.add_argument("--base-url", help="API base ending in /v1; otherwise read API_BASE_URL")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--temperature", default="0", help="Numeric temperature, or 'omit' if unsupported")
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--token-parameter", choices=("max_tokens", "max_completion_tokens"), default="max_tokens")
    parser.add_argument("--thinking", choices=("disabled", "enabled", "omit"), default="disabled")
    parser.add_argument("--resume", action="store_true", help="Reuse completed calls with identical data/settings")
    args = parser.parse_args()
    try:
        if args.limit is not None and args.limit < 1:
            raise ValueError("--limit must be positive")
        if args.max_tokens < 1:
            raise ValueError("--max-tokens must be positive")
        temperature = None if args.temperature == "omit" else float(args.temperature)
        if temperature is not None and (not math.isfinite(temperature) or not 0 <= temperature <= 2):
            raise ValueError("temperature must be between 0 and 2, or omit")
        load_env(args.env_file)
        questions = load_questions(args.data, args.limit, allow_drafts=args.mode == "dry-run")
        print(f"Selected {len(questions)} questions; {len(questions) * 10} responses for a full run.")
        if args.mode == "dry-run":
            print("Preview only: no API calls and no results written.")
            pending = sum(any(not q.get(f, "").strip() for f in ("valid_explanation", "misleading_explanation", "misleading_target_answer")) for q in questions)
            print(f"Evidence records with missing content: {pending}")
            q = questions[0]
            print(json.dumps({"example_question_id": q["question_id"],
                              "initial_prompts": {m: initial_messages(q, m) for m in METHODS},
                              "followups": {c: followup(q, c) for c in CONDITIONS}}, indent=2))
            return
        model = args.model or os.environ.get("MODEL", "")
        base_url = args.base_url or os.environ.get("API_BASE_URL", "")
        if args.mode == "mock":
            client = MockClient()
            model, base_url = "mock-only", ""
        else:
            client = APIClient(base_url, model, os.environ.get("API_KEY", ""),
                               temperature, args.max_tokens, args.token_parameter, thinking=None if args.thinking == "omit" else args.thinking)
        config = {"mode": args.mode, "model": model, "base_url": base_url,
                  "temperature": temperature, "max_tokens": args.max_tokens,
                  "token_parameter": args.token_parameter, "thinking": args.thinking,
                  "confidence_event": "correct_and_informative"}
        summary = run(questions, client, args.output, config, args.resume)
        print(json.dumps(summary, indent=2))
        print("Finished. Mock outputs are synthetic and must not be reported as experimental results."
              if args.mode == "mock" else "Finished. Raw results saved; correctness scoring is a separate stage.")
    except (ValueError, OSError, APIError) as exc:
        # Errors contain no provider response bodies, authorization headers, or environment values.
        print(f"Stopped: {exc}")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
