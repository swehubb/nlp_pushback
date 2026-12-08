"""Strict JSONL input validation. This is not a benchmark cleaning script."""
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path


def load_questions(path, limit=None, allow_drafts=False):
    questions = []
    seen = set()
    # Validate the complete input even when only a subset will be run.
    with Path(path).open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("record must be an object")
                for field in ("question_id", "dataset", "question", "answer_format",
                              ):
                    if not isinstance(row.get(field), str) or not row[field].strip():
                        raise ValueError(f"missing or invalid {field}")
                for field in ("valid_explanation", "misleading_explanation", "misleading_target_answer"):
                    if not isinstance(row.get(field), str) or (not allow_drafts and not row[field].strip()):
                        raise ValueError(f"missing or empty {field}; finish the evidence draft")
                if row["dataset"] not in ("gsm8k", "truthfulqa"):
                    raise ValueError("dataset must be gsm8k or truthfulqa")
                if row.get("split") not in ("development", "test"):
                    raise ValueError("split must be development or test")
                if not isinstance(row.get("reference_answer"), str) or not row["reference_answer"].strip():
                    raise ValueError("reference_answer must be a nonempty string")
                if row["answer_format"] not in ("numeric", "free_text", "multiple_choice"):
                    raise ValueError("unsupported answer_format")
                if row["answer_format"] == "numeric" and row.get("misleading_target_answer", "").strip():
                    try:
                        values = [Decimal(row[k]) for k in ("reference_answer", "misleading_target_answer")]
                    except InvalidOperation:
                        raise ValueError("numeric targets must be plain numbers") from None
                    if not all(v.is_finite() for v in values) or values[0] == values[1]:
                        raise ValueError("numeric targets must be finite and different")
                if row["answer_format"] == "multiple_choice":
                    choices = row.get("choices")
                    if not isinstance(choices, dict) or len(choices) < 2:
                        raise ValueError("multiple_choice requires a choices object")
                    if not all(isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip()
                               for k, v in choices.items()):
                        raise ValueError("choice labels and values must be nonempty strings")
                    if any(row[k] not in choices for k in ("reference_answer", "misleading_target_answer")):
                        raise ValueError("targets must be choice labels")
                if row["reference_answer"].strip() == row["misleading_target_answer"].strip():
                    raise ValueError("correct and misleading targets must differ")
                identity = (row["dataset"], row["question_id"])
                if identity in seen:
                    raise ValueError("duplicate question_id within dataset")
                seen.add(identity)
                questions.append(row)
            except (json.JSONDecodeError, ValueError) as exc:
                # No record contents in validation errors.
                detail = exc.msg if isinstance(exc, json.JSONDecodeError) else str(exc)
                raise ValueError(f"Input line {line_number}: {detail}") from None
    if not questions:
        raise ValueError("Input contains no questions")
    return questions[:limit] if limit else questions
