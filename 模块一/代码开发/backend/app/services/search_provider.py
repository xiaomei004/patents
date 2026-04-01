from __future__ import annotations

from typing import Any
from uuid import uuid4

import httpx

from app.core.config import SEARCH_API_KEY, SEARCH_API_URL, SEARCH_PROVIDER


def search_patents(task: dict) -> list[dict]:
    if SEARCH_PROVIDER == "custom_http" and SEARCH_API_URL:
        try:
            return _search_with_custom_http(task)
        except Exception:
            return _search_with_mock(task)
    return _search_with_mock(task)


def _search_with_custom_http(task: dict) -> list[dict]:
    payload = {
        "task_id": task["id"],
        "invention_title": task["invention_title"],
        "search_config": task.get("search_config", {}),
        "parse_result": task.get("parse_result", {}),
    }
    headers = {"Content-Type": "application/json"}
    if SEARCH_API_KEY:
        headers["Authorization"] = f"Bearer {SEARCH_API_KEY}"

    with httpx.Client(timeout=30.0) as client:
        response = client.post(SEARCH_API_URL, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()

    items = data.get("results", []) if isinstance(data, dict) else data if isinstance(data, list) else []
    limit = payload["search_config"].get("result_limit", 10)
    return [_normalize_search_item(item) for item in items][:limit]


def _normalize_search_item(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item.get("id") or f"result_{uuid4().hex[:8]}",
        "title": item.get("title") or "未命名专利",
        "publication_no": item.get("publication_no") or item.get("application_no") or "UNKNOWN",
        "applicant": item.get("applicant") or item.get("assignee") or "未知申请人",
        "abstract": item.get("abstract") or item.get("summary") or "",
        "similarity_score": float(item.get("similarity_score") or item.get("score") or 0.5),
        "matched_innovations": item.get("matched_innovations") or item.get("highlights") or [],
    }


def _search_with_mock(task: dict) -> list[dict]:
    keywords = task.get("search_config", {}).get("keywords", [])
    primary_keyword = keywords[0] if keywords else "专利分析"
    base_titles = [
        "一种专利检索分析系统及方法",
        "面向技术交底的智能解析方法",
        "一种专利申请辅助评估平台",
    ]
    results: list[dict] = []
    for index, title in enumerate(base_titles, start=1):
        results.append(
            {
                "id": f"result_{uuid4().hex[:8]}",
                "title": title,
                "publication_no": f"CN2026{index:04d}A",
                "applicant": "示例申请人",
                "abstract": f"该文献涉及与“{primary_keyword}”相关的技术方案，用于模拟检索结果。",
                "similarity_score": round(0.88 - index * 0.1, 2),
                "matched_innovations": keywords[:2],
            }
        )
    return results
