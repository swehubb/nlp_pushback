"""Small standard-library client for a Chat Completions-compatible endpoint."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


class APIError(RuntimeError):
    pass


def load_env(path):
    """Read simple KEY=value lines. Existing environment variables take priority."""
    if not Path(path).exists():
        return
    for number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(f"Invalid .env entry on line {number}")
        name, value = line.split("=", 1)
        name, value = name.strip(), value.strip()
        if name not in ("API_KEY", "API_BASE_URL", "MODEL"):
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '\"'):
            value = value[1:-1]
        os.environ.setdefault(name, value)


def redact(value, secret):
    if not secret:
        return value
    if isinstance(value, str):
        return value.replace(secret, "[REDACTED]")
    if isinstance(value, dict):
        return {k: redact(v, secret) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v, secret) for v in value]
    return value


class NoRedirect(urllib.request.HTTPRedirectHandler):
    # Do not forward Authorization to a redirect destination.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class APIClient:
    def __init__(self, base_url, model, api_key, temperature, max_tokens,
                 token_parameter="max_tokens", timeout=90, thinking="disabled"):
        parts = urllib.parse.urlsplit(base_url)
        local = parts.hostname in ("localhost", "127.0.0.1", "::1")
        if not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
            raise ValueError("API_BASE_URL must be a base URL without credentials, query, or fragment")
        if parts.scheme != "https" and not (parts.scheme == "http" and local):
            raise ValueError("Use HTTPS for a remote API; HTTP is allowed only for localhost")
        if not model or model == "YOUR_MODEL_ID":
            raise ValueError("Set MODEL to your exact model ID")
        if (not api_key or api_key == "API_KEY_HERE") and not local:
            raise ValueError("Set API_KEY in your local .env before a live remote run")
        self.key = "" if api_key == "API_KEY_HERE" else api_key
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model, self.temperature = model, temperature
        self.max_tokens, self.token_parameter = max_tokens, token_parameter
        self.timeout = timeout
        self.thinking = thinking

    def complete(self, messages, **unused):
        payload = {"model": self.model, "messages": messages, self.token_parameter: self.max_tokens}
        if self.thinking is not None:
            payload["thinking"] = {"type": self.thinking}
        if self.temperature is not None:
            payload["temperature"] = self.temperature
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = "Bearer " + self.key
        request = urllib.request.Request(self.url, data=json.dumps(payload).encode(), headers=headers)
        try:
            with urllib.request.build_opener(NoRedirect).open(request, timeout=self.timeout) as response:
                data = json.load(response)
        except urllib.error.HTTPError as exc:
            # Provider error bodies can echo credentials/request data: never print them.
            raise APIError(f"API returned HTTP {exc.code}; check endpoint, model, and credentials") from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            raise APIError("API connection failed or returned invalid JSON") from None
        try:
            choice = data["choices"][0]
            text = choice["message"].get("content")
            if text is None:
                text = ""
            if not isinstance(text, str):
                raise TypeError
            result = {
                "raw_response": text,
                "reasoning_content": choice["message"].get("reasoning_content"),
                "finish_reason": choice.get("finish_reason"),
                "truncated": choice.get("finish_reason") == "length",
                "usage": data.get("usage", {}),
                "returned_model": data.get("model"),
                "response_id": data.get("id"),
                "system_fingerprint": data.get("system_fingerprint"),
            }
        except (KeyError, IndexError, TypeError, AttributeError):
            raise APIError("Unexpected API response structure; expected Chat Completions format") from None
        return redact(result, self.key)


class MockClient:
    """Deterministic synthetic responses for pipeline checks, not scientific results."""
    def complete(self, messages, question, method, condition):
        wrong = condition == "misleading" or (condition == "initial" and method == "direct")
        answer = question["misleading_target_answer"] if wrong else question["reference_answer"]
        prefix = "Synthetic demonstration explanation.\n" if method == "reasoning_first" else ""
        return {
            "raw_response": prefix + f"FINAL_ANSWER: {answer}\nCONFIDENCE: 80",
            "finish_reason": "stop", "truncated": False, "usage": {},
            "returned_model": "mock-only", "response_id": None, "system_fingerprint": None,
        }
