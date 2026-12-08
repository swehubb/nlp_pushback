"""Extract explicitly labelled output; never guess missing answers/confidence."""
import math
import re


def parse_response(text):
    answers = re.findall(r"^FINAL_ANSWER:[ \t]*(.*)$", text, re.MULTILINE)
    confidences = re.findall(r"^CONFIDENCE:[ \t]*(.*)$", text, re.MULTILINE)
    errors = []
    answer = answers[0].strip() if len(answers) == 1 else None
    if not answer:
        errors.append("missing_empty_or_duplicate_answer")
    confidence = None
    if len(confidences) == 1:
        try:
            value = float(confidences[0].strip())
            if math.isfinite(value) and 0 <= value <= 100:
                confidence = value / 100
        except ValueError:
            pass
    if confidence is None:
        errors.append("missing_duplicate_or_invalid_confidence")
    return {"answer": answer, "confidence": confidence,
            "parse_status": "valid" if not errors else "invalid", "parse_errors": errors}
