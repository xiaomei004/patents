from __future__ import annotations

import json
import re
from typing import Any, Callable

import httpx

from app.core.config import ANTHROPIC_API_KEY, ANTHROPIC_BASE_URL, ANTHROPIC_MODEL


def _build_headers() -> dict[str, str] | None:
    if not ANTHROPIC_API_KEY:
        return None
    return {
        "x-api-key": ANTHROPIC_API_KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }


HEADERS = _build_headers()


def is_enabled() -> bool:
    return HEADERS is not None


def complete_json(
    *,
    system_prompt: str,
    user_prompt: str,
    fallback: Callable[[], dict[str, Any]],
) -> dict[str, Any]:
    text = complete_text(system_prompt=system_prompt, user_prompt=user_prompt, fallback=lambda: "")
    if not text:
        return fallback()
    try:
        parsed = _parse_json_text(text)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        return fallback()
    return fallback()


def complete_text(
    *,
    system_prompt: str,
    user_prompt: str,
    fallback: Callable[[], str],
) -> str:
    if HEADERS is None:
        return fallback()

    try:
        text = _request_completion(system_prompt=system_prompt, user_prompt=user_prompt)
        return text or fallback()
    except Exception:
        return fallback()


def _request_completion(*, system_prompt: str, user_prompt: str) -> str:
    base_url = ANTHROPIC_BASE_URL.rstrip("/")
    url = f"{base_url}/v1/messages"
    payload = {
        "model": ANTHROPIC_MODEL,
        "max_tokens": 1200,
        "system": system_prompt,
        "messages": [
            {
                "role": "user",
                "content": [{"type": "text", "text": user_prompt}],
            }
        ],
    }
    with httpx.Client(timeout=60.0) as client:
        response = client.post(url, headers=HEADERS, json=payload)
        response.raise_for_status()
        return _extract_text_from_response(response.json())


def _extract_text_from_response(response: Any) -> str:
    parts: list[str] = []
    content = response.get("content", []) if isinstance(response, dict) else []
    for block in content:
        block_type = block.get("type", "")
        if block_type == "text":
            parts.append(block.get("text", ""))
    return "\n".join(part for part in parts if part).strip()


def _parse_json_text(text: str) -> Any:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    fenced = re.search(r"```json\s*([\s\S]*?)```", text)
    if fenced:
        return json.loads(fenced.group(1).strip())

    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        return json.loads(match.group(0))
    raise json.JSONDecodeError("No JSON object found", text, 0)
