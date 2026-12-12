"""Optional inference on an Ollama server with cloud features disabled."""

import http.client
import json
import os
import re
from collections import Counter

from . import LocalModelError

OPEN_MODEL = "hf.co/akhaliq/open-humanizer-4b"
GO_MODEL = "hf.co/gohumanize/gohumanize-open-humanizer"
ORIGINAL_MODEL = "hf.co/jialinyyzz/humanizer"
FEATHER_MODEL = "feather-humanizer:12b"
_PROFILES = {
    OPEN_MODEL: ("Open Humanizer 4B", False),
    GO_MODEL: ("GoHumanize 4B", True),
    ORIGINAL_MODEL: ("Humanizer 12B · Feather", True),
}
MAX_DRAFT_BYTES = 6000

# Exact completion format from humanizer/promptfmt.py (see NOTICE.feather).
_FEATHER_INSTRUCTION = """Rewrite the text below so it reads like a person wrote it, not a language model.

Reorganize it as you see fit. Vary sentence length on purpose. Cut hedging,
throat-clearing, and any sentence that only announces what comes next.
Prefer the concrete word over the abstract one. It is fine to sound uneven.

Every fact, number, unit, date, name and quotation must survive unchanged."""

_CHAT_INSTRUCTION = (
    "You are an editor. The user's message is the draft to edit. "
    "Rewrite it in its original language using clear, natural prose. "
    "Preserve meaning, uncertainty, numbers, names, dates, units, citations, "
    "URLs, quotations, and Markdown structure. Do not add claims. "
    "Return only the complete revised draft."
)

# GoHumanize training prompt with an added instruction to preserve attribution and uncertainty.
_GO_INSTRUCTION = (
    "Rewrite the following text so that it reads as if a person wrote it: varied sentence "
    "length, concrete wording, natural rhythm, no filler transitions. Keep the meaning, the "
    "facts and the order of ideas. Return only the rewritten text. "
    "Preserve the original speaker, level of certainty, and attribution. Do not add or strengthen claims."
)

_LEVEL_INSTRUCTIONS = {
    "light": "Make minimal edits to awkward or redundant phrasing.",
    "medium": "Tighten wording and vary sentence rhythm where helpful.",
    "strong": "Revise clunky sentences more freely while retaining all details.",
}

_FACTS = re.compile(
    r'https?://[^\s<>"\]\)]+|[\w.+-]+@[\w-]+(?:\.[\w-]+)+|'
    r'"[^"\n]+"|'
    r'[+−-]?\d+(?:[.,:/-]\d+)*%?'
)
_MAX_RESPONSE = 4 * 1024 * 1024


def _request(path, payload=None, timeout=3):
    # A literal loopback address and HTTPConnection also bypass proxy env and redirects.
    try:
        port = int(os.environ.get("AI_HUMANIZER_OLLAMA_PORT", "11434"))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise LocalModelError("AI_HUMANIZER_OLLAMA_PORT must be a port from 1 to 65535.") from None

    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        if payload is None:
            connection.request("GET", path)
        else:
            connection.request("POST", path, json.dumps(payload), {"Content-Type": "application/json"})

        response = connection.getresponse()
        if response.status == 404 and path == "/api/status":
            raise LocalModelError("Update Ollama to a version with /api/status for local-only verification.")
        if response.status != 200:
            raise LocalModelError(f"Ollama returned HTTP {response.status}. Check the model and retry.", 502)

        body = response.read(_MAX_RESPONSE + 1)
        if len(body) > _MAX_RESPONSE:
            raise LocalModelError("Ollama returned an oversized response.", 502)
        data = json.loads(body)
        if not isinstance(data, dict):
            raise ValueError
        return data
    except TimeoutError:
        raise LocalModelError("Ollama timed out. Check the server or try a smaller model.", 504) from None
    except (OSError, http.client.HTTPException):
        raise LocalModelError("Start local Ollama with OLLAMA_NO_CLOUD=1.") from None
    except ValueError:
        raise LocalModelError("Ollama returned an invalid response.", 502) from None
    finally:
        connection.close()


def _profile_id(name):
    if name.casefold() == FEATHER_MODEL:
        return ORIGINAL_MODEL
    return name.split(":", 1)[0].casefold()


def installed_models():
    """Return supported author-published presets installed in local Ollama."""
    cloud = _request("/api/status").get("cloud")
    if not isinstance(cloud, dict) or cloud.get("disabled") is not True:
        raise LocalModelError("Restart Ollama with OLLAMA_NO_CLOUD=1 to use local models.")

    entries = _request("/api/tags").get("models")
    if not isinstance(entries, list):
        raise LocalModelError("Ollama returned an invalid model list.", 502)
    names = set()
    for model in entries:
        if not isinstance(model, dict):
            continue
        name = model.get("model") or model.get("name")
        if (isinstance(name, str) and name and not model.get("remote_model")
                and not model.get("remote_host")
                and _profile_id(name) in _PROFILES
                and not name.casefold().endswith(("-cloud", ":cloud"))):
            names.add(name)

    return sorted(names, key=lambda name: (tuple(_PROFILES).index(_profile_id(name)),
                                           name.casefold(), name))


def model_options():
    options = []
    for model in installed_models():
        label, fixed = _PROFILES[_profile_id(model)]
        quant = model.partition(":")[2]
        if quant and quant.casefold() not in ("latest", "12b"):
            label += f" ({quant})"
        options.append({"id": model, "label": label, "fixed_settings": fixed})
    return options


def _completion_prompt(text):
    return _FEATHER_INSTRUCTION + "\n\n" + text.strip() + "\n\n### Rewritten:\n\n"


def _fingerprints(text):
    text = text.translate(str.maketrans('“”', '""'))
    return Counter(token.rstrip(".,;:!?") for token in _FACTS.findall(text))


def rewrite_with_model(text, model, level="medium", seed=7):
    text = text.strip()
    if not text:
        raise LocalModelError("Paste some text first.", 400)
    try:
        draft_size = len(text.encode("utf-8"))
    except UnicodeEncodeError:
        raise LocalModelError("The draft contains invalid Unicode.", 400) from None
    if draft_size > MAX_DRAFT_BYTES:
        raise LocalModelError("Local model mode accepts up to 6 KB per draft. Split it or use Quick rules.", 413)

    names = installed_models()
    lookup = model.casefold()
    installed = next((name for name in names if name.casefold() in (lookup, f"{lookup}:latest")), None)
    if not installed:
        raise LocalModelError("Choose a supported Humanizer model installed in local Ollama.", 400)
    profile = _profile_id(installed)

    request = {
        "model": installed, "stream": False,
        "options": {"seed": seed, "num_ctx": 8192, "num_predict": 4096},
    }
    if profile == ORIGINAL_MODEL:
        # This fine-tune uses completion, with fixed sampling and no strength prompt.
        request.update(raw=True, prompt=_completion_prompt(text))
        request["options"].update(temperature=1.0, top_p=0.95, top_k=0,
                                  min_p=0, repeat_penalty=1.0, stop=[], num_predict=2048)
        data = _request("/api/generate", request, timeout=180)
        output = data.get("response")
    elif profile == GO_MODEL:
        # Ollama's imported Qwen template always opens a thinking block.
        # Render the published template's enable_thinking=False form directly.
        if any(token in text for token in ("<|im_start|>", "<|im_end|>", "<|endoftext|>")):
            raise LocalModelError("GoHumanize cannot rewrite drafts with chat control tokens.", 400)
        request.update(raw=True, prompt=(
            f"<|im_start|>system\n{_GO_INSTRUCTION}<|im_end|>\n"
            f"<|im_start|>user\n{text}<|im_end|>\n"
            "<|im_start|>assistant\n<think>\n\n</think>\n\n"
        ))
        request["options"].update(temperature=0.3, top_p=0.9, stop=["<|im_end|>"])
        data = _request("/api/generate", request, timeout=180)
        output = data.get("response")
    else:
        instruction = f"{_CHAT_INSTRUCTION} {_LEVEL_INSTRUCTIONS[level]}"
        request.update(think=False, messages=[
            {"role": "system", "content": instruction},
            {"role": "user", "content": text},
        ])
        request["options"]["temperature"] = 0.2
        data = _request("/api/chat", request, timeout=180)
        message = data.get("message")
        output = message.get("content") if isinstance(message, dict) else None

    if data.get("done_reason") == "length":
        raise LocalModelError("The model ran out of output space. Try a shorter draft.", 422)
    if data.get("done") is not True or not isinstance(output, str) or not output.strip():
        raise LocalModelError("The model did not return a complete rewrite. Try again.", 502)

    output = output.strip()
    warnings = []
    if _fingerprints(text) != _fingerprints(output):
        warnings.append("Numbers, links, emails, or quoted text changed. Check the diff before using.")
    return {"text": output, "level": level, "changes": {}, "model": installed, "warnings": warnings}
