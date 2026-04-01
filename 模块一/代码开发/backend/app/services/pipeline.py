from __future__ import annotations

import re

from app.services import llm_client
from app.services.search_provider import search_patents


def _truncate(text: str, length: int = 600) -> str:
    return text[:length].strip() if text else ""


def _documents_text(task: dict) -> str:
    return "\n\n".join(doc["raw_text"] for doc in task.get("documents", []))


def _documents_text_by_role(task: dict, document_role: str) -> str:
    return "\n\n".join(
        doc["raw_text"]
        for doc in task.get("documents", [])
        if doc.get("document_role", "source") == document_role
    )


def infer_task_metadata(file_name: str, text: str) -> dict[str, str]:
    sanitized = _sanitize_source_text(text)
    lines = _split_lines(sanitized)

    invention_title = _extract_invention_title(lines)
    if not invention_title:
        invention_title = _extract_title_from_filename(file_name)

    tech_field = _extract_tech_field(sanitized, lines)
    task_name = f"{invention_title or '???????'}-????"
    return {
        "task_name": task_name,
        "invention_title": invention_title or "???????",
        "tech_field": tech_field,
    }


def _document_briefs(task: dict, document_role: str, limit: int = 10, excerpt_length: int = 500) -> str:
    docs = [doc for doc in task.get("documents", []) if doc.get("document_role", "source") == document_role][:limit]
    parts: list[str] = []
    for doc in docs:
        excerpt = _clean_line(doc.get("raw_text", ""))[:excerpt_length]
        parts.append(f"文件名：{doc.get('file_name', '')}\n内容摘要：{excerpt}")
    return "\n\n".join(parts)


def _clean_line(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip("：:；; \n\t")


def _split_lines(text: str) -> list[str]:
    return [_clean_line(line) for line in text.splitlines() if _clean_line(line)]


def _normalize_heading_label(line: str) -> str:
    normalized = _clean_line(line)
    normalized = re.sub(r"^[??????????0-9]+[?.?]\s*", "", normalized)
    return normalized


def _extract_invention_title(lines: list[str]) -> str:
    for index, line in enumerate(lines[:12]):
        normalized = _normalize_heading_label(line)
        if normalized.startswith("????"):
            inline = _clean_line(re.sub(r"^????[:?]?", "", normalized))
            if inline and inline != "????":
                return inline
            for candidate in lines[index + 1 : index + 4]:
                next_line = _clean_line(candidate)
                if not next_line:
                    continue
                next_heading = _normalize_heading_label(next_line)
                if next_heading.startswith(("????", "????", "????", "????")):
                    break
                if 6 <= len(next_line) <= 120 and "???" not in next_line:
                    return next_line

    for line in lines[:6]:
        normalized = _normalize_heading_label(line)
        if 6 <= len(normalized) <= 120 and "???" not in normalized and "????" not in normalized:
            return normalized
    return ""


def _extract_title_from_filename(file_name: str) -> str:
    title = re.sub(r"\.[^.]+$", "", file_name)
    title = re.sub(r"^[?(]?\s*?????\s*[)?]?", "", title, flags=re.IGNORECASE)
    title = re.sub(r"^\s*[?(].*??????.*?[)?]\s*", "", title, flags=re.IGNORECASE)
    title = re.sub(r"\[\d+\]$", "", title)
    return _clean_line(title)


def _extract_tech_field(sanitized: str, lines: list[str]) -> str:
    tech_field = _section(
        sanitized,
        [r"1\.\s*????", r"?[?.]\s*????", r"????"],
        [r"2\.\s*????", r"?[?.]\s*????", r"????", r"????", r"????"],
    ) or _line_section(sanitized, ["????"], ["????", "????", "????"])
    tech_field = _clean_line(tech_field)
    if tech_field:
        tech_field = re.split(r"(?=?[?.]|2\.\s*|????|????|????)", tech_field, maxsplit=1)[0]
        tech_field = _clean_line(tech_field)
        if tech_field and tech_field != "????":
            return tech_field

    for index, line in enumerate(lines[:20]):
        normalized = _normalize_heading_label(line)
        if normalized.startswith("????"):
            inline = _clean_line(re.sub(r"^????[:?]?", "", normalized))
            if inline and inline != "????":
                return inline
            collected: list[str] = []
            for candidate in lines[index + 1 : index + 4]:
                next_line = _clean_line(candidate)
                if not next_line:
                    continue
                next_heading = _normalize_heading_label(next_line)
                if next_heading.startswith(("????", "????", "????")):
                    break
                collected.append(next_line)
            return _clean_line(" ".join(collected))
    return ""


def _sanitize_source_text(text: str) -> str:
    cleaned = text
    cleaned = re.sub(r"【[^】]{0,1200}】", "", cleaned)
    cleaned = re.sub(r"\[[^\]]{0,400}\]", "", cleaned)
    noisy_phrases = [
        "发明的目的或任务应当针对背景技术中存在的问题",
        "由对背景技术的描述合乎逻辑地导出",
        "不应一概笼统地写成为了",
        "发明专利申请的核心是说明书中公开的",
        "此外，还要客观地指出背景技术中存在的问题和缺点",
        "引证文献、资料的，应写明其出处",
        "要对最接近发明的同类已有技术状况加以分析说明",
        "实事求是地指出已有技术的问题尽可能分析存在的原因",
    ]
    kept_lines: list[str] = []
    for line in cleaned.splitlines():
        stripped = _clean_line(line)
        if not stripped:
            continue
        if any(phrase in stripped for phrase in noisy_phrases):
            continue
        kept_lines.append(stripped)
    return "\n".join(kept_lines)


def _extract_other_content_segments(text: str) -> list[str]:
    segments: list[str] = []
    for pattern in [r"【[^】]{10,1200}】", r"\[[^\]]{10,400}\]"]:
        for match in re.findall(pattern, text):
            cleaned = _clean_line(match.strip("【】[]"))
            if cleaned and cleaned not in segments:
                segments.append(cleaned[:200])

    noisy_phrases = [
        "发明的目的或任务应当针对背景技术中存在的问题",
        "由对背景技术的描述合乎逻辑地导出",
        "不应一概笼统地写成为了",
        "发明专利申请的核心是说明书中公开的",
        "此外，还要客观地指出背景技术中存在的问题和缺点",
        "引证文献、资料的，应写明其出处",
        "要对最接近发明的同类已有技术状况加以分析说明",
        "实事求是地指出已有技术的问题尽可能分析存在的原因",
        "撰写技术方案时",
        "对于本发明是否还有其他替代方案",
        "附：如果出现英文缩写",
        "下面结合实例与附图详细说明",
        "参阅附图可知",
    ]
    for line in text.splitlines():
        stripped = _clean_line(line)
        if any(phrase in stripped for phrase in noisy_phrases):
            short = stripped[:200]
            if short and short not in segments:
                segments.append(short)
    return segments[:8]


def _section(text: str, start_patterns: list[str], end_patterns: list[str]) -> str:
    start_match = None
    for pattern in start_patterns:
        start_match = re.search(pattern, text, re.IGNORECASE)
        if start_match:
            break
    if not start_match:
        return ""

    tail = text[start_match.end() :]
    end_index = len(tail)
    for pattern in end_patterns:
        match = re.search(pattern, tail, re.IGNORECASE)
        if match:
            end_index = min(end_index, match.start())
    return tail[:end_index].strip()


def _line_section(text: str, start_titles: list[str], end_titles: list[str]) -> str:
    lines = _split_lines(text)
    normalized_start_titles = [title.replace(" ", "") for title in start_titles]
    normalized_end_titles = [title.replace(" ", "") for title in end_titles]

    start_index = -1
    for index, line in enumerate(lines):
        compact = line.replace(" ", "")
        if any(title in compact for title in normalized_start_titles):
            start_index = index + 1
            break

    if start_index == -1:
        return ""

    collected: list[str] = []
    for line in lines[start_index:]:
        compact = line.replace(" ", "")
        if any(title in compact for title in normalized_end_titles):
            break
        collected.append(line)
    return "\n".join(collected).strip()


def _extract_bullets(section_text: str) -> list[str]:
    items: list[str] = []
    for line in _split_lines(section_text):
        normalized = re.sub(r"^[（(]?\d+[)）.]?\s*", "", line)
        normalized = re.sub(r"^[SＳ]\d+\s*", "", normalized, flags=re.IGNORECASE)
        normalized = normalized.lstrip("-•·")
        normalized = _clean_line(normalized)
        if normalized and normalized not in items:
            items.append(normalized)
    return items


def _extract_step_innovations(section_text: str) -> list[str]:
    matches = re.findall(r"([SＳ]\d+[^\n：:]{0,40}[：:][^\n]+)", section_text, flags=re.IGNORECASE)
    items: list[str] = []
    for item in matches:
        cleaned = _clean_line(item)
        if cleaned and cleaned not in items:
            items.append(cleaned)
    return items


def _contains_noise(text: str) -> bool:
    noise_markers = [
        "发明的目的或任务应当",
        "发明专利申请的核心是说明书中公开的",
        "引证文献、资料的，应写明其出处",
        "要对最接近发明的同类已有技术状况加以分析说明",
        "撰写技术方案时",
        "对于本发明是否还有其他替代方案",
        "附：如果出现英文缩写",
        "参阅附图可知",
        "附图及附图的简单说明",
    ]
    return any(marker in text for marker in noise_markers)


def _filter_section_lines(section_text: str) -> list[str]:
    blocked_prefixes = [
        "撰写技术方案时",
        "对于本发明是否还有其他替代方案",
        "附：如果出现英文缩写",
        "下面结合实例与附图详细说明",
        "参阅附图可知",
        "图1",
        "图 1",
        "图2",
        "图 2",
        "五、附图及附图的简单说明",
    ]
    items: list[str] = []
    for line in _split_lines(section_text):
        if _contains_noise(line):
            continue
        if any(line.startswith(prefix) for prefix in blocked_prefixes):
            continue
        items.append(line)
    return items


def _extract_core_technical_content(section_text: str) -> list[str]:
    step_matches = re.findall(
        r"(第[一二三四五六七八九十]+步[，,:：][^\n]+|[SＳ]\d+[^\n：:]{0,40}[：:][^\n]+)",
        section_text,
        flags=re.IGNORECASE,
    )
    items: list[str] = []
    for item in step_matches:
        cleaned = _clean_line(item)
        if cleaned and not _contains_noise(cleaned) and cleaned not in items:
            items.append(cleaned)
    if items:
        return items[:8]

    for line in _filter_section_lines(section_text):
        normalized = re.sub(r"^[（(]?\d+[)）.]?\s*", "", line)
        normalized = normalized.lstrip("-•·")
        normalized = _clean_line(normalized)
        if not normalized:
            continue
        if normalized.startswith("本发明的目的是") or normalized.startswith("本发明提供"):
            continue
        if normalized not in items:
            items.append(normalized)
        if len(items) >= 8:
            break
    return items


def _valid_parse_result(result: dict) -> bool:
    if not isinstance(result, dict):
        return False
    technical_content = result.get("core_technical_content", [])
    effects = result.get("technical_effects", [])
    if isinstance(technical_content, str) and _contains_noise(technical_content):
        return False
    if isinstance(effects, str) and _contains_noise(effects):
        return False
    return True


STOPWORDS = {
    "本发明",
    "发明",
    "方法",
    "系统",
    "装置",
    "模块",
    "步骤",
    "技术方案",
    "有益效果",
    "实施方式",
    "用于",
    "一种",
    "包括",
    "进行",
    "实现",
    "提升",
    "提高",
    "降低",
    "优化",
    "支持",
}

SYNONYM_MAP = {
    "LoRA": ["低秩适配", "参数高效微调"],
    "低秩": ["低秩适配", "参数高效微调"],
    "参数高效微调": ["LoRA", "低秩适配"],
    "多模态": ["跨模态", "多模态模型"],
    "跨模态": ["多模态", "跨模态对齐"],
    "Transformer": ["注意力机制", "Transformer架构"],
    "注意力": ["注意力机制", "模态感知权重"],
    "量化": ["量化压缩", "模型压缩"],
    "dropout": ["模态dropout", "随机屏蔽"],
    "训练": ["模型训练", "联合训练"],
}

EFFECT_FALLBACK_HINTS = [
    ("精度", "提高对齐精度"),
    ("准确率", "提升任务准确率"),
    ("参数", "降低训练参数量"),
    ("周期", "缩短训练周期"),
    ("鲁棒", "提升模态缺失鲁棒性"),
    ("泛化", "增强模型泛化能力"),
    ("收敛", "提升模型收敛速度"),
    ("性能", "提升整体性能"),
]


def _split_phrase_candidates(value: str) -> list[str]:
    text = _clean_line(value)
    if not text:
        return []
    text = re.sub(r"^[SＳ]\d+\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^[（(]?\d+[)）.]?\s*", "", text)
    parts = re.split(r"[，,。；;：:\(\)（）/]|以及|并且|同时|通过|采用|针对|引入|构建|生成|实现", text)
    return [_clean_line(part) for part in parts if _clean_line(part)]


def _is_good_keyword(text: str) -> bool:
    if not text or len(text) < 2 or len(text) > 18:
        return False
    if text in STOPWORDS:
        return False
    if re.fullmatch(r"[A-Za-z0-9\s\-_/]+", text):
        return len(text) <= 20
    if all(word in text for word in ("文本", "图像", "音频")) and len(text) > 10:
        return False
    return True


def _normalize_keywords(items: list[str], limit: int = 10) -> list[str]:
    cleaned: list[str] = []
    for item in items:
        for candidate in _split_phrase_candidates(item):
            if not _is_good_keyword(candidate):
                continue
            if candidate not in cleaned:
                cleaned.append(candidate)
            if len(cleaned) >= limit:
                return cleaned
    return cleaned


def _normalize_effect_keywords(items: list[str], limit: int = 6) -> list[str]:
    cleaned: list[str] = []
    for item in items:
        text = _clean_line(item)
        if not text:
            continue
        parts = re.split(r"[；;。]", text)
        for part in parts:
            part = _clean_line(part)
            if not part:
                continue
            part = re.sub(r"^(可|能够|实现)", "", part)
            if 4 <= len(part) <= 24 and part not in cleaned:
                cleaned.append(part)
            if len(cleaned) >= limit:
                return cleaned
    return cleaned


def _derive_synonyms(keywords: list[str], limit: int = 8) -> list[str]:
    derived: list[str] = []
    for keyword in keywords:
        for key, values in SYNONYM_MAP.items():
            if key.lower() in keyword.lower():
                for value in values:
                    if value != keyword and value not in derived:
                        derived.append(value)
                        if len(derived) >= limit:
                            return derived
    for keyword in keywords:
        if "对齐" in keyword and "跨模态对齐" not in derived:
            derived.append("跨模态对齐")
        if "训练" in keyword and "模型训练" not in derived:
            derived.append("模型训练")
        if len(derived) >= limit:
            break
    return derived[:limit]


def _derive_effect_keywords(effects: list[str], keywords: list[str], limit: int = 5) -> list[str]:
    cleaned = _normalize_effect_keywords(effects, limit=limit)
    if cleaned:
        return cleaned[:limit]

    derived: list[str] = []
    source_items = effects + keywords
    for item in source_items:
        for hint, replacement in EFFECT_FALLBACK_HINTS:
            if hint in item and replacement not in derived:
                derived.append(replacement)
                if len(derived) >= limit:
                    return derived

    if not derived and keywords:
        if any("LoRA".lower() in item.lower() or "低秩" in item for item in keywords):
            derived.append("降低训练参数量")
        if any("dropout".lower() in item.lower() or "模态" in item for item in keywords):
            derived.append("提升模态缺失鲁棒性")
        if any("Transformer".lower() in item.lower() or "注意力" in item for item in keywords):
            derived.append("提高跨模态对齐精度")
    return derived[:limit]


def _build_search_expression(keywords: list[str]) -> str:
    if not keywords:
        return ""
    groups = [keywords[:2], keywords[2:5], keywords[5:8]]
    expression_parts: list[str] = []
    for group in groups:
        group = [item for item in group if item]
        if not group:
            continue
        if len(group) == 1:
            expression_parts.append(group[0])
        else:
            expression_parts.append("(" + " OR ".join(group) + ")")
    return " AND ".join(expression_parts[:3])


def _heuristic_parse(text: str, title: str) -> dict:
    sanitized_text = _sanitize_source_text(text)
    other_content_segments = _extract_other_content_segments(text)

    tech_field = _section(
        sanitized_text,
        [r"1\.\s*技术领域", r"一[、.]\s*技术领域", r"技术领域"],
        [r"2\.\s*背景技术", r"二[、.]\s*背景技术", r"背景技术"],
    ) or _line_section(sanitized_text, ["技术领域"], ["背景技术", "发明内容"])

    technical_problem = _line_section(
        sanitized_text,
        ["发明目的", "发明目的或任务", "要解决的技术问题"],
        ["技术解决方案", "技术方案", "有益效果", "具体实施方式"],
    ) or _section(
        sanitized_text,
        [r"3(?:\.\d+)?\s*要解决的技术问题", r"要解决的技术问题", r"发明目的"],
        [r"3(?:\.\d+)?\s*技术方案", r"技术解决方案", r"技术方案", r"有益效果"],
    )

    technical_solution = _line_section(
        sanitized_text,
        ["技术解决方案", "技术方案"],
        ["有益效果", "发明效果", "具体实施方式", "附图及附图的简单说明", "附图说明"],
    ) or _section(
        sanitized_text,
        [r"3(?:\.\d+)?\s*技术方案", r"技术解决方案", r"技术方案"],
        [
            r"3(?:\.\d+)?\s*有益效果",
            r"有益效果",
            r"发明效果",
            r"4\.\s*具体实施方式",
            r"具体实施方式",
            r"附图及附图的简单说明",
            r"附图说明",
        ],
    )

    beneficial_effects = _line_section(
        sanitized_text,
        ["有益效果", "技术效果", "发明效果"],
        ["具体实施方式", "实施例", "附图及附图的简单说明", "附图说明"],
    ) or _section(
        sanitized_text,
        [r"3(?:\.\d+)?\s*有益效果", r"有益效果", r"技术效果", r"发明效果"],
        [r"4\.\s*具体实施方式", r"具体实施方式", r"实施例", r"附图及附图的简单说明", r"附图说明"],
    )

    core_technical_content = _extract_core_technical_content(technical_solution)

    technical_effects = _extract_bullets("\n".join(_filter_section_lines(beneficial_effects)))[:6]
    body_content_segments: list[str] = []
    for segment in [tech_field, technical_problem, technical_solution, beneficial_effects]:
        cleaned = _clean_line(segment)
        if cleaned and cleaned not in body_content_segments:
            body_content_segments.append(cleaned[:400])

    summary_parts = [
        f"发明名称：{title}" if title else "",
        f"技术领域：{_clean_line(tech_field)}" if tech_field else "",
        f"技术方案：{_clean_line(technical_solution)[:1800]}" if technical_solution else "",
    ]
    tech_summary = "\n".join(part for part in summary_parts if part).strip()
    if not tech_summary:
        tech_summary = _truncate(text or title or "暂无技术交底内容", 1200)

    risk_notes: list[str] = []
    if not technical_solution:
        risk_notes.append("未稳定识别“技术方案”章节，请检查文档结构。")
    if not technical_effects:
        risk_notes.append("未稳定识别“有益效果”章节，请人工确认。")
    if other_content_segments:
        risk_notes.append("已识别并剔除部分模板说明/填写指导内容。")
    risk_notes.append("当前结果基于规则抽取生成，请人工复核。")

    return {
        "tech_summary": tech_summary,
        "core_technical_content": core_technical_content[:8],
        "technical_effects": technical_effects[:6],
        "body_content_segments": body_content_segments[:6],
        "other_content_segments": other_content_segments[:6],
        "risk_notes": risk_notes,
    }


def parse_technical_solution(task: dict) -> dict:
    text = _documents_text_by_role(task, "source") or _documents_text(task)
    title = task.get("invention_title", "")
    sanitized_text = _sanitize_source_text(text)
    heuristic_result = _heuristic_parse(text, title)

    def fallback() -> dict:
        return heuristic_result

    llm_result = llm_client.complete_json(
        system_prompt=(
            "你是专利代理场景中的技术分析助手。"
            "请仅根据输入材料，提取技术方案摘要、核心技术内容、技术效果。"
            "忽略技术交底书模板中的填写说明、写作指导、方括号/书名号内的指导文字。"
            "同时区分正文内容与其他内容，其他内容是模板说明、写作指导、填写提示。"
            "优先识别“发明目的”“技术解决方案”“有益效果”中的实体内容。"
            "不得编造事实。必须输出 JSON 对象，字段为："
            "tech_summary, core_technical_content, technical_effects, body_content_segments, other_content_segments, risk_notes。"
        ),
        user_prompt=f"发明名称：{title}\n\n技术材料：\n{sanitized_text}",
        fallback=fallback,
    )
    if not _valid_parse_result(llm_result):
        return heuristic_result
    return {
        "tech_summary": _clean_line(str(llm_result.get("tech_summary") or heuristic_result["tech_summary"])) or heuristic_result["tech_summary"],
        "core_technical_content": llm_result.get("core_technical_content") or heuristic_result["core_technical_content"],
        "technical_effects": llm_result.get("technical_effects") or heuristic_result["technical_effects"],
        "body_content_segments": llm_result.get("body_content_segments") or heuristic_result["body_content_segments"],
        "other_content_segments": llm_result.get("other_content_segments") or heuristic_result["other_content_segments"],
        "risk_notes": llm_result.get("risk_notes") or heuristic_result["risk_notes"],
    }


def generate_search_config(task: dict) -> dict:
    parse_result = task.get("parse_result", {})
    technical_content = parse_result.get("core_technical_content", []) or parse_result.get("technical_features", [])
    effects = parse_result.get("technical_effects", [])
    semantic_context = _document_briefs(task, "semantic_result", limit=10, excerpt_length=400)

    def clean_config(config: dict) -> dict:
        keywords = _normalize_keywords(
            config.get("keywords", []) + technical_content,
            limit=10,
        )
        synonyms = _normalize_keywords(config.get("synonyms", []), limit=8)
        if not synonyms:
            synonyms = _derive_synonyms(keywords, limit=8)
        else:
            derived_synonyms = _derive_synonyms(keywords, limit=8)
            synonyms = (synonyms + [item for item in derived_synonyms if item not in synonyms])[:8]

        effect_keywords = _derive_effect_keywords(config.get("effect_keywords", []) + effects, keywords, limit=5)
        return {
            "keywords": keywords[:8],
            "synonyms": [item for item in synonyms if item not in keywords][:8],
            "effect_keywords": effect_keywords[:5],
            "search_expression": _build_search_expression(keywords[:8]),
            "ipc_codes": _normalize_keywords(config.get("ipc_codes", []), limit=4) or ["G06F"],
            "cpc_codes": _normalize_keywords(config.get("cpc_codes", []), limit=4) or ["G06F16/35"],
            "result_limit": max(5, min(int(config.get("result_limit", 10) or 10), 50)),
        }

    def fallback() -> dict:
        raw_keywords = _normalize_keywords(technical_content, limit=10)
        return clean_config(
            {
                "keywords": raw_keywords,
                "synonyms": raw_keywords[1:5],
                "effect_keywords": effects[:4],
                "search_expression": _build_search_expression(raw_keywords[:8]),
                "ipc_codes": ["G06F", "G06Q"],
                "cpc_codes": ["G06F16/35"],
                "result_limit": 10,
            }
        )

    raw_config = llm_client.complete_json(
        system_prompt=(
            "你是专利检索辅助助手。"
            "请基于技术方案结构化结果以及语义检索得到的相关专利摘要，生成核心创新点关键词、技术效果关键词、同义词/近义词、布尔检索表达式、IPC/CPC 候选分类。"
            "关键词必须是可直接用于检索的短语，不要输出整句。"
            "每个关键词尽量控制在2到12个字，优先输出算法、结构、机制、训练策略类术语。"
            "不要输出“本发明、方法、系统、模块、提高、优化”等泛词。"
            "必须输出 JSON 对象，字段为：keywords, synonyms, effect_keywords, search_expression, ipc_codes, cpc_codes, result_limit。"
        ),
        user_prompt=(
            f"技术方案结构化结果：\n{parse_result}\n\n"
            f"语义检索相关专利摘要：\n{semantic_context or '当前未上传语义检索结果文档。'}"
        ),
        fallback=fallback,
    )
    return clean_config(raw_config)


def run_patent_search(task: dict) -> list[dict]:
    return search_patents(task)


def analyze_patentability(task: dict) -> dict:
    parse_result = task.get("parse_result", {})
    comparison_briefs = _document_briefs(task, "comparison", limit=10, excerpt_length=500)
    comparison_docs = [doc for doc in task.get("documents", []) if doc.get("document_role") == "comparison"]
    comparison_count = len(comparison_docs)

    def fallback() -> dict:
        return {
            "novelty_result": "risk",
            "novelty_reason": f"当前已上传 {comparison_count} 篇待对比专利文件，需要结合人工复核确认是否存在完全相同方案。",
            "inventiveness_result": "risk",
            "inventiveness_reason": "已进入源文件与待对比文件的人工对比阶段，需重点比较区别技术特征和技术效果。",
            "practicality_result": "pass",
            "practicality_reason": "从当前交底材料看，方案具备可实现性描述。",
            "overall_risk_level": "medium",
            "application_recommendation": "建议结合待对比文件进一步筛选最接近的对比文件，再确定申请与答复策略。",
            "strategy_suggestion": "优先围绕核心技术内容和技术效果进行逐篇比对，沉淀区别点。",
        }

    return llm_client.complete_json(
        system_prompt=(
            "你是专利可专利性分析助手。"
            "请基于源文件的核心技术内容、技术效果，以及人工筛选上传的待对比专利文件，分别对新颖性、创造性、实用性做初步分析。"
            "不要输出最终法律结论。必须输出 JSON 对象，字段为："
            "novelty_result, novelty_reason, inventiveness_result, inventiveness_reason, "
            "practicality_result, practicality_reason, overall_risk_level, application_recommendation, strategy_suggestion。"
        ),
        user_prompt=f"技术方案：\n{parse_result}\n\n待对比文件：\n{comparison_briefs}",
        fallback=fallback,
    )


def generate_report(task: dict) -> dict:
    analysis = task["analysis"]
    parse_result = task["parse_result"]
    comparison_docs = [doc for doc in task.get("documents", []) if doc.get("document_role") == "comparison"]

    def fallback_markdown() -> str:
        return f"""# 专利性分析报告

## 基本信息

- 任务名称：{task['task_name']}
- 发明名称：{task['invention_title']}

## 技术方案摘要

{parse_result['tech_summary']}

## 核心创新点

{chr(10).join(f"- {item}" for item in parse_result['core_technical_content'])}

## 技术效果

{chr(10).join(f"- {item}" for item in parse_result['technical_effects'])}

## 待对比文件概况

- 待对比文件数量：{len(comparison_docs)}

## 三性分析

- 新颖性：{analysis['novelty_result']}，{analysis['novelty_reason']}
- 创造性：{analysis['inventiveness_result']}，{analysis['inventiveness_reason']}
- 实用性：{analysis['practicality_result']}，{analysis['practicality_reason']}

## 综合建议

- 风险等级：{analysis['overall_risk_level']}
- 申请建议：{analysis['application_recommendation']}
- 策略建议：{analysis['strategy_suggestion']}
"""

    markdown = llm_client.complete_text(
        system_prompt=(
            "你是专利性分析报告撰写助手。"
            "请根据给定结构化内容生成一份正式、克制、可供代理人修改的分析报告。"
            "输出 Markdown，结构清晰，不要编造事实。"
        ),
        user_prompt=(
            f"任务信息：{task['task_name']} / {task['invention_title']}\n\n"
            f"技术方案解析：{parse_result}\n\n"
            f"三性分析：{analysis}\n\n"
            f"待对比文件：{_document_briefs(task, 'comparison', limit=10, excerpt_length=300)}"
        ),
        fallback=fallback_markdown,
    )

    return {
        "report_title": f"{task['invention_title']}-专利性分析报告",
        "report_markdown": markdown,
        "version": 1,
    }
