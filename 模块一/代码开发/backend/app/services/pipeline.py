from __future__ import annotations

import re

from app.services import llm_client
from app.services.search_provider import search_patents


SECTION_HEADING_PATTERN = re.compile(r"^[一二三四五六七八九十0-9]+[、.．]\s*")
TITLE_HINTS = ("发明名称",)
TECH_FIELD_HINTS = ("技术领域",)
BACKGROUND_HINTS = ("背景技术", "现有技术")
CONTENT_HINTS = ("发明内容", "技术方案", "技术解决方案")
EFFECT_HINTS = ("有益效果", "技术效果")

NOISE_PHRASES = [
    "发明的目的或任务应当针对背景技术中存在的问题",
    "由对背景技术的描述合乎逻辑地导出",
    "不应一概笼统地写成为了克服背景技术的缺点",
    "发明专利申请的核心是说明书中公开的",
    "撰写技术方案时",
    "对于本发明是否还有其他替代方案",
    "附：如果出现英文缩写",
    "参阅附图可知",
    "下面结合实例与附图详细说明",
]

OTHER_CONTENT_PREFIXES = [
    "撰写技术方案时",
    "对于本发明是否还有其他替代方案",
    "附：如果出现英文缩写",
    "下面结合实例与附图详细说明",
    "参阅附图可知",
    "图1",
    "图2",
    "图3",
    "五、附图及附图的简单说明",
]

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
    "提高",
    "提升",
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
    "注意力": ["注意力机制", "权重分配"],
    "量化": ["量化压缩", "模型压缩"],
    "dropout": ["随机失活", "模态dropout"],
    "训练": ["模型训练", "联合训练"],
}

EFFECT_FALLBACK_HINTS = [
    ("精度", "提高预测精度"),
    ("准确", "提升预测准确性"),
    ("参数", "降低参数量"),
    ("周期", "缩短训练周期"),
    ("鲁棒", "提升鲁棒性"),
    ("稳定", "增强稳定性"),
    ("效率", "提升处理效率"),
    ("性能", "提升整体性能"),
]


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


def _document_briefs(task: dict, document_role: str, limit: int = 10, excerpt_length: int = 500) -> str:
    docs = [doc for doc in task.get("documents", []) if doc.get("document_role", "source") == document_role][:limit]
    parts: list[str] = []
    for doc in docs:
        excerpt = re.sub(r"\s+", " ", doc.get("raw_text", "")).strip()[:excerpt_length]
        parts.append(f"文件名：{doc.get('file_name', '')}\n内容摘要：{excerpt}")
    return "\n\n".join(parts)


def _clean_line(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip("：:；;，, 。.\n\t")


def _split_lines(text: str) -> list[str]:
    return [_clean_line(line) for line in text.splitlines() if _clean_line(line)]


def _normalize_heading_label(line: str) -> str:
    return SECTION_HEADING_PATTERN.sub("", _clean_line(line))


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
    start_index = -1
    for index, line in enumerate(lines):
        compact = line.replace(" ", "")
        if any(title in compact for title in start_titles):
            start_index = index + 1
            break

    if start_index == -1:
        return ""

    collected: list[str] = []
    for line in lines[start_index:]:
        compact = line.replace(" ", "")
        if any(title in compact for title in end_titles):
            break
        collected.append(line)
    return "\n".join(collected).strip()


def _sanitize_source_text(text: str) -> str:
    cleaned = text
    cleaned = re.sub(r"【[^】]{0,1200}】", "", cleaned)
    cleaned = re.sub(r"\[[^\]]{0,400}\]", "", cleaned)

    kept_lines: list[str] = []
    for line in cleaned.splitlines():
        stripped = _clean_line(line)
        if not stripped:
            continue
        if any(phrase in stripped for phrase in NOISE_PHRASES):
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

    for line in _split_lines(text):
        if any(line.startswith(prefix) for prefix in OTHER_CONTENT_PREFIXES):
            if line not in segments:
                segments.append(line[:200])
    return segments[:8]


def _contains_noise(text: str) -> bool:
    return any(marker in text for marker in NOISE_PHRASES)


def _extract_invention_title(lines: list[str]) -> str:
    for index, line in enumerate(lines[:12]):
        normalized = _normalize_heading_label(line)
        if normalized.startswith(TITLE_HINTS):
            inline = _clean_line(re.sub(r"^发明名称[:：]?", "", normalized))
            if inline and inline != "发明名称":
                return inline
            for candidate in lines[index + 1 : index + 4]:
                next_line = _clean_line(candidate)
                if not next_line:
                    continue
                next_heading = _normalize_heading_label(next_line)
                if next_heading.startswith(TECH_FIELD_HINTS + BACKGROUND_HINTS + CONTENT_HINTS):
                    break
                if 6 <= len(next_line) <= 120 and "发明名称" not in next_line:
                    return next_line

    for line in lines[:6]:
        normalized = _normalize_heading_label(line)
        if 6 <= len(normalized) <= 120 and "发明名称" not in normalized:
            return normalized
    return ""


def _extract_title_from_filename(file_name: str) -> str:
    title = re.sub(r"\.[^.]+$", "", file_name)
    title = re.sub(r"^[（(]?\s*技术交底书\s*[）)]?", "", title, flags=re.IGNORECASE)
    title = re.sub(r"^\s*[（(].*技术交底书.*?[）)]\s*", "", title, flags=re.IGNORECASE)
    title = re.sub(r"\[\d+\]$", "", title)
    return _clean_line(title)


def _extract_tech_field(sanitized: str, lines: list[str]) -> str:
    tech_field = _section(
        sanitized,
        [r"1\.\s*技术领域", r"一[、.．]\s*技术领域", r"技术领域"],
        [r"2\.\s*背景技术", r"二[、.．]\s*背景技术", r"背景技术", r"现有技术", r"发明内容"],
    ) or _line_section(sanitized, ["技术领域"], ["背景技术", "现有技术", "发明内容"])
    tech_field = _clean_line(tech_field)
    if tech_field:
        tech_field = re.split(r"(?=二[、.．]|2\.\s*|背景技术|现有技术|发明内容)", tech_field, maxsplit=1)[0]
        tech_field = _clean_line(tech_field)
        if tech_field and tech_field != "技术领域":
            return tech_field

    for index, line in enumerate(lines[:20]):
        normalized = _normalize_heading_label(line)
        if normalized.startswith("技术领域"):
            inline = _clean_line(re.sub(r"^技术领域[:：]?", "", normalized))
            if inline and inline != "技术领域":
                return inline
            collected: list[str] = []
            for candidate in lines[index + 1 : index + 4]:
                next_line = _clean_line(candidate)
                if not next_line:
                    continue
                next_heading = _normalize_heading_label(next_line)
                if next_heading.startswith(BACKGROUND_HINTS + CONTENT_HINTS):
                    break
                collected.append(next_line)
            return _clean_line(" ".join(collected))
    return ""


def infer_task_metadata(file_name: str, text: str) -> dict[str, str]:
    sanitized = _sanitize_source_text(text)
    lines = _split_lines(sanitized)

    invention_title = _extract_invention_title(lines) or _extract_title_from_filename(file_name)
    tech_field = _extract_tech_field(sanitized, lines)
    task_name = f"{invention_title or '未命名发明'}-分析任务"
    return {
        "task_name": task_name,
        "invention_title": invention_title or "未命名发明",
        "tech_field": tech_field,
    }


def _filter_section_lines(section_text: str) -> list[str]:
    items: list[str] = []
    for line in _split_lines(section_text):
        if _contains_noise(line):
            continue
        if any(line.startswith(prefix) for prefix in OTHER_CONTENT_PREFIXES):
            continue
        items.append(line)
    return items


def _extract_core_technical_content(section_text: str) -> list[str]:
    step_matches = re.findall(
        r"(第[一二三四五六七八九十0-9]+步[：:].+|S\d+[：:].+)",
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
        normalized = re.sub(r"^[（(]?\d+[)）]?\s*", "", line)
        normalized = normalized.lstrip("-•·")
        normalized = _clean_line(normalized)
        if not normalized:
            continue
        if normalized.startswith(("本发明的目的是", "本发明提供")):
            continue
        if normalized not in items:
            items.append(normalized)
        if len(items) >= 8:
            break
    return items


def _extract_effects(effect_text: str) -> list[str]:
    items: list[str] = []
    for line in _filter_section_lines(effect_text):
        line = re.split(r"(?=附图|图1|图2|图3)", line, maxsplit=1)[0]
        normalized = re.sub(r"^[（(]?\d+[)）]?\s*", "", line)
        normalized = normalized.lstrip("-•·")
        normalized = _clean_line(normalized)
        if normalized and normalized not in items:
            items.append(normalized)
        if len(items) >= 6:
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


def _heuristic_parse(text: str, title: str) -> dict:
    sanitized_text = _sanitize_source_text(text)
    other_content_segments = _extract_other_content_segments(text)

    technical_solution = _line_section(
        sanitized_text,
        ["技术解决方案", "技术方案", "发明内容"],
        ["有益效果", "技术效果", "具体实施方式", "附图及附图的简单说明"],
    ) or _section(
        sanitized_text,
        [r"技术解决方案", r"技术方案", r"发明内容"],
        [r"有益效果", r"技术效果", r"具体实施方式", r"附图及附图的简单说明"],
    )

    effect_section = _line_section(
        sanitized_text,
        ["有益效果", "技术效果"],
        ["附图及附图的简单说明", "具体实施方式", "附图说明"],
    ) or _section(
        sanitized_text,
        [r"有益效果", r"技术效果"],
        [r"附图及附图的简单说明", r"具体实施方式", r"附图说明"],
    )

    body_content_segments = _filter_section_lines(technical_solution)[:10]
    core_technical_content = _extract_core_technical_content(technical_solution)
    technical_effects = _extract_effects(effect_section)

    if not core_technical_content and body_content_segments:
        core_technical_content = body_content_segments[:6]

    tech_summary_parts = core_technical_content[:3] or body_content_segments[:3]
    tech_summary = "；".join(tech_summary_parts)
    if not tech_summary:
        tech_summary = _truncate(sanitized_text, 400) or title

    risk_notes: list[str] = []
    if not technical_solution:
        risk_notes.append("未稳定识别到“技术方案/技术解决方案/发明内容”章节，请人工复核源文件。")
    if not technical_effects:
        risk_notes.append("未稳定识别到“有益效果/技术效果”章节，请人工补充。")
    if other_content_segments:
        risk_notes.append("文档中包含模板说明或附图说明等非正文内容，系统已尽量过滤。")

    return {
        "tech_summary": tech_summary,
        "core_technical_content": core_technical_content[:8],
        "technical_effects": technical_effects[:6],
        "body_content_segments": body_content_segments,
        "other_content_segments": other_content_segments,
        "risk_notes": risk_notes[:5],
    }


def parse_technical_solution(task: dict) -> dict:
    source_text = _documents_text_by_role(task, "source")
    title = task.get("invention_title", "")
    heuristic = _heuristic_parse(source_text, title)

    def fallback() -> dict:
        return heuristic

    result = llm_client.complete_json(
        system_prompt=(
            "你是专利代理场景下的技术交底解析助手。"
            "请注意区分正文内容与模板说明、填写指导、附图说明等非正文内容。"
            "只输出以下字段的 JSON：tech_summary, core_technical_content, technical_effects, body_content_segments, other_content_segments, risk_notes。"
            "其中 core_technical_content 只保留核心技术步骤、模型结构、输入输出关系、关键处理方法；"
            "technical_effects 只保留技术效果，不要混入背景技术和模板说明。"
        ),
        user_prompt=f"发明名称：{title}\n\n源文件全文：\n{source_text}",
        fallback=fallback,
    )

    if not _valid_parse_result(result):
        return heuristic

    cleaned = {
        "tech_summary": _clean_line(result.get("tech_summary", heuristic["tech_summary"])) or heuristic["tech_summary"],
        "core_technical_content": [
            item for item in (_clean_line(x) for x in result.get("core_technical_content", [])) if item
        ][:8]
        or heuristic["core_technical_content"],
        "technical_effects": [
            item for item in (_clean_line(x) for x in result.get("technical_effects", [])) if item
        ][:6]
        or heuristic["technical_effects"],
        "body_content_segments": [
            item for item in (_clean_line(x) for x in result.get("body_content_segments", [])) if item
        ][:10]
        or heuristic["body_content_segments"],
        "other_content_segments": [
            item for item in (_clean_line(x) for x in result.get("other_content_segments", [])) if item
        ][:8]
        or heuristic["other_content_segments"],
        "risk_notes": [
            item for item in (_clean_line(x) for x in result.get("risk_notes", [])) if item
        ][:5]
        or heuristic["risk_notes"],
    }
    return cleaned


def _split_phrase_candidates(value: str) -> list[str]:
    text = _clean_line(value)
    if not text:
        return []
    text = re.sub(r"^[S第]\d+\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^[（(]?\d+[)）]?\s*", "", text)
    parts = re.split(r"[，,。；;（）()/]|以及|并且|同时|通过|采用|针对|引入|构建|生成|实现", text)
    return [_clean_line(part) for part in parts if _clean_line(part)]


def _is_good_keyword(text: str) -> bool:
    if not text or len(text) < 2 or len(text) > 18:
        return False
    if text in STOPWORDS:
        return False
    blocked_exact = {
        "发明目的",
        "技术方案",
        "技术解决方案",
        "第一步",
        "第二步",
        "第三步",
        "第四步",
        "第五步",
        "测区特点",
        "关键因素",
        "影响因素",
        "核心步骤",
        "处理方法",
    }
    if text in blocked_exact:
        return False
    blocked_substrings = [
        "本发明",
        "提供一种",
        "用于",
        "步骤",
        "方案",
        "目的",
        "特点",
        "确定影响",
        "后续模型",
        "输入项",
        "作为误差项",
        "为后续模型",
    ]
    if any(item in text for item in blocked_substrings):
        return False
    if re.fullmatch(r"[A-Za-z0-9\s\-_/]+", text):
        return len(text) <= 20
    return True


def _normalize_keywords(items: list[str], limit: int = 10) -> list[str]:
    cleaned: list[str] = []
    for item in items:
        for candidate in _split_phrase_candidates(item):
            if not _is_good_keyword(candidate):
                continue
            if len(candidate) <= 3 and not re.search(r"[A-Za-z]", candidate):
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
        parts = re.split(r"[，,。；;]", text)
        for part in parts:
            part = _clean_line(part)
            if not part:
                continue
            part = re.sub(r"^(可以|能够|实现)", "", part)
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
    return derived[:limit]


def _normalize_patent_class_codes(items: list[str], limit: int = 6) -> list[str]:
    raw_parts: list[str] = []
    for item in items:
        if item is None:
            continue
        text = str(item).replace("\r", "\n")
        for part in re.split(r"[\n,;；、]+", text):
            candidate = _clean_line(part).upper()
            if candidate:
                raw_parts.append(candidate)

    merged: list[str] = []
    current_parent = ""
    for part in raw_parts:
        compact = re.sub(r"\s+", " ", part).replace("／", "/")

        full_match = re.match(r"^([A-HY]\d{2}[A-Z])\s*(\d+)(?:\s*/\s*(\d+))?$", compact)
        if full_match:
            section, main_group, sub_group = full_match.groups()
            normalized = f"{section} {main_group}"
            if sub_group:
                normalized = f"{normalized}/{sub_group}"
            current_parent = f"{section} {main_group}"
            if normalized not in merged:
                merged.append(normalized)
            continue

        parent_match = re.match(r"^([A-HY]\d{2}[A-Z])\s*(\d+)$", compact)
        if parent_match:
            current_parent = f"{parent_match.group(1)} {parent_match.group(2)}"
            if current_parent not in merged:
                merged.append(current_parent)
            continue

        child_match = re.match(r"^(\d{1,4})$", compact)
        if child_match and current_parent:
            normalized = f"{current_parent}/{child_match.group(1)}"
            if merged and merged[-1] == current_parent:
                merged[-1] = normalized
            elif normalized not in merged:
                merged.append(normalized)
            continue

        if re.match(r"^[A-HY]\d{2}[A-Z]\s*\d+/\d+$", compact):
            normalized = re.sub(r"\s*/\s*", "/", compact)
            normalized = re.sub(r"\s+", " ", normalized)
            current_parent = normalized.split("/")[0]
            if normalized not in merged:
                merged.append(normalized)

    cleaned: list[str] = []
    for code in merged:
        if code not in cleaned:
            cleaned.append(code)
        if len(cleaned) >= limit:
            break
    return cleaned


def _derive_effect_keywords(effects: list[str], keywords: list[str], limit: int = 5) -> list[str]:
    cleaned = _normalize_effect_keywords(effects, limit=limit)
    if cleaned:
        filtered = [
            item
            for item in cleaned
            if not any(
                bad in item
                for bad in ["通过二者结合", "本发明", "针对单点数据建模", "所需数据", "利用了"]
            )
        ]
        if filtered:
            return filtered[:limit]

    derived: list[str] = []
    source_items = effects + keywords
    for item in source_items:
        for hint, replacement in EFFECT_FALLBACK_HINTS:
            if hint in item and replacement not in derived:
                derived.append(replacement)
                if len(derived) >= limit:
                    return derived
    return derived[:limit]


def _build_search_expression(
    keywords: list[str],
    synonyms: list[str] | None = None,
    effect_keywords: list[str] | None = None,
    ipc_codes: list[str] | None = None,
) -> str:
    synonyms = synonyms or []
    effect_keywords = effect_keywords or []
    ipc_codes = ipc_codes or []

    keyword_group = list(dict.fromkeys([item for item in keywords[:4] if item]))
    synonym_group = list(dict.fromkeys([item for item in synonyms[:4] if item]))
    effect_group = list(dict.fromkeys([item for item in effect_keywords[:3] if item]))
    ipc_group = list(dict.fromkeys([item for item in ipc_codes[:2] if item]))

    expression_parts: list[str] = []
    if keyword_group:
        expression_parts.append("(" + " OR ".join(keyword_group) + ")" if len(keyword_group) > 1 else keyword_group[0])
    if synonym_group:
        expression_parts.append("(" + " OR ".join(synonym_group) + ")" if len(synonym_group) > 1 else synonym_group[0])
    if effect_group:
        expression_parts.append("(" + " OR ".join(effect_group) + ")" if len(effect_group) > 1 else effect_group[0])
    if ipc_group:
        expression_parts.append("IPC:(" + " OR ".join(ipc_group) + ")")

    return " AND ".join(expression_parts)


def generate_search_config(task: dict) -> dict:
    parse_result = task.get("parse_result", {})
    technical_content = parse_result.get("core_technical_content", [])
    effects = parse_result.get("technical_effects", [])
    semantic_context = _document_briefs(task, "semantic_result", limit=10, excerpt_length=400)

    def clean_config(config: dict) -> dict:
        keywords = _normalize_keywords(config.get("keywords", []) + technical_content, limit=10)
        preferred_keywords = [
            item
            for item in keywords
            if any(
                hint in item.lower()
                for hint in [
                    "分析",
                    "网络",
                    "模型",
                    "lstm",
                    "bnn",
                    "gnss",
                    "北斗",
                    "降水",
                    "预报",
                    "偏最小二乘",
                    "奇异谱",
                    "归一化",
                    "离群",
                ]
            )
        ]
        if preferred_keywords:
            keywords = preferred_keywords + [item for item in keywords if item not in preferred_keywords]
        synonyms = _normalize_keywords(config.get("synonyms", []), limit=8)
        if not synonyms:
            synonyms = _derive_synonyms(keywords, limit=8)
        else:
            derived_synonyms = _derive_synonyms(keywords, limit=8)
            synonyms = (synonyms + [item for item in derived_synonyms if item not in synonyms])[:8]

        effect_keywords = _derive_effect_keywords(config.get("effect_keywords", []) + effects, keywords, limit=5)
        ipc_codes = _normalize_patent_class_codes(config.get("ipc_codes", []), limit=4) or ["G06F"]
        cpc_codes = _normalize_patent_class_codes(config.get("cpc_codes", []), limit=4) or ["G06F16/35"]

        keywords = keywords[:6]
        synonyms = [item for item in synonyms if item not in keywords][:6]
        effect_keywords = effect_keywords[:4]
        return {
            "keywords": keywords,
            "synonyms": synonyms,
            "effect_keywords": effect_keywords,
            "search_expression": _build_search_expression(keywords, synonyms, effect_keywords, ipc_codes),
            "ipc_codes": ipc_codes,
            "cpc_codes": cpc_codes,
            "result_limit": max(5, min(int(config.get("result_limit", 10) or 10), 50)),
        }

    def fallback() -> dict:
        raw_keywords = _normalize_keywords(technical_content, limit=10)
        return clean_config(
            {
                "keywords": raw_keywords,
                "synonyms": raw_keywords[1:5],
                "effect_keywords": effects[:4],
                "search_expression": "",
                "ipc_codes": ["G06F"],
                "cpc_codes": ["G06F16/35"],
                "result_limit": 10,
            }
        )

    raw_config = llm_client.complete_json(
        system_prompt=(
            "你是专利检索辅助助手。"
            "请基于源文件结构化结果和语义检索结果摘要，生成可直接用于下一轮人工检索的关键词包。"
            "必须输出 JSON，字段为 keywords, synonyms, effect_keywords, search_expression, ipc_codes, cpc_codes, result_limit。"
            "关键词必须是短语，不要输出整句；优先保留算法、结构、机制、处理步骤类术语。"
        ),
        user_prompt=(
            f"源文件结构化结果：\n{parse_result}\n\n"
            f"语义检索结果摘要：\n{semantic_context or '当前未上传语义检索结果文档。'}"
        ),
        fallback=fallback,
    )
    return clean_config(raw_config)


def run_patent_search(task: dict) -> list[dict]:
    return search_patents(task)


def _meaningful_feature_items(items: list[str], limit: int = 5) -> list[str]:
    blocked_prefixes = ("发明目的", "技术方案", "技术解决方案", "发明内容", "第一步", "第二步")
    blocked_exact = {"发明目的", "技术方案", "技术解决方案", "发明内容"}
    cleaned: list[str] = []
    for item in items:
        text = _clean_line(item)
        if not text:
            continue
        if text in blocked_exact:
            continue
        if any(text.startswith(prefix) for prefix in blocked_prefixes[:4]):
            continue
        if text not in cleaned:
            cleaned.append(text)
        if len(cleaned) >= limit:
            break
    return cleaned


def _extract_key_terms(text: str, limit: int = 8) -> list[str]:
    terms = _normalize_keywords([text], limit=limit * 2)
    filtered = [term for term in terms if len(term) >= 3][:limit]
    return filtered


def _best_comparison_doc(task: dict, feature_items: list[str]) -> dict | None:
    comparison_docs = [doc for doc in task.get("documents", []) if doc.get("document_role") == "comparison"]
    if not comparison_docs:
        return None

    feature_terms = []
    for item in feature_items:
        feature_terms.extend(_extract_key_terms(item, limit=4))
    feature_terms = list(dict.fromkeys(feature_terms))

    best_doc = comparison_docs[0]
    best_score = -1
    for doc in comparison_docs:
        raw_text = (doc.get("raw_text") or "").lower()
        score = sum(1 for term in feature_terms if term.lower() in raw_text)
        if score > best_score:
            best_score = score
            best_doc = doc
    return best_doc


def _doc_excerpt(doc: dict | None, length: int = 180) -> str:
    if not doc:
        return ""
    text = _clean_line(doc.get("raw_text", ""))
    return _truncate(text, length)


def _feature_overlap(feature_items: list[str], doc: dict | None) -> tuple[list[str], list[str]]:
    if not doc:
        return [], feature_items
    raw_text = (doc.get("raw_text") or "").lower()
    matched: list[str] = []
    unmatched: list[str] = []
    for item in feature_items:
        terms = _extract_key_terms(item, limit=4)
        if terms and any(term.lower() in raw_text for term in terms):
            matched.append(item)
        else:
            unmatched.append(item)
    return matched, unmatched


def analyze_patentability(task: dict) -> dict:
    parse_result = task.get("parse_result", {})
    comparison_briefs = _document_briefs(task, "comparison", limit=10, excerpt_length=500)
    comparison_docs = [doc for doc in task.get("documents", []) if doc.get("document_role") == "comparison"]
    comparison_count = len(comparison_docs)

    def fallback() -> dict:
        core_items = _meaningful_feature_items(parse_result.get("core_technical_content", []), limit=5)
        effect_items = parse_result.get("technical_effects", [])[:3]
        core_text = "；".join(core_items) if core_items else "尚未稳定提取出核心技术内容"
        effect_text = "；".join(effect_items) if effect_items else "尚未稳定提取出技术效果"
        best_doc = _best_comparison_doc(task, core_items)
        best_doc_name = best_doc.get("file_name", "当前待对比文件") if best_doc else "当前待对比文件"
        best_doc_excerpt = _doc_excerpt(best_doc) or "未能从待对比文件中提取稳定摘要。"
        matched_features, unmatched_features = _feature_overlap(core_items, best_doc)
        distinguishing_features = unmatched_features or core_items[:3]

        field_text = task.get("tech_field") or "源文件技术领域未填写"
        field_compare = (
            f"源文件技术领域为“{field_text}”。当前最接近的待对比文件为“{best_doc_name}”，"
            f"其摘要内容主要包括：{best_doc_excerpt}。从关键词重合情况看，二者处于相关技术方向，"
            f"但是否属于完全相同的技术领域仍需结合完整权利要求和说明书人工确认。"
        )
        problem_compare = (
            f"源文件重点解决的问题可概括为：{_truncate(parse_result.get('tech_summary', ''), 140) or '提升特定场景下降水预报精度与稳定性'}。"
            f"待对比文件“{best_doc_name}”目前可见内容为：{best_doc_excerpt}。"
            "初步看二者都与天气/降水预测相关，但是否针对相同的小范围场景、同类输入数据和轻量化目标，还需要继续核对。"
        )
        solution_compare = (
            f"源文件当前识别出的核心技术内容包括：{core_text}。"
            f"待对比文件“{best_doc_name}”的可见摘要为：{best_doc_excerpt}。"
            "从现有文本看，建议重点围绕输入数据类型、关键建模步骤、预测模型结构以及时序处理方式继续逐项对比。"
        )
        innovation_compare = (
            f"已识别到的核心技术特征中，与待对比文件存在明显文本重合的特征包括："
            f"{'；'.join(matched_features) if matched_features else '暂未发现稳定的直接重合特征'}。"
            f"当前更值得继续核对的特征包括：{'；'.join(distinguishing_features) if distinguishing_features else '暂无'}。"
            f"对应技术效果可优先关注：{effect_text}。"
        )
        closest_prior_art = (
            f"当前最接近的现有技术可暂定为“{best_doc_name}”。"
            f"其主要可见内容为：{best_doc_excerpt}"
        )
        teaching_judgment = (
            "从当前可见摘要尚不能直接得出对比文件已经给出将全部区别技术特征组合应用到本案方案中的明确技术启示。"
            "后续应继续结合完整说明书、权利要求以及是否存在相同技术效果来判断创造性。"
        )
        return {
            "technical_field_comparison": field_compare,
            "technical_problem_comparison": problem_compare,
            "technical_solution_comparison": solution_compare,
            "innovation_feature_comparison": innovation_compare,
            "closest_prior_art": closest_prior_art,
            "distinguishing_features": distinguishing_features,
            "technical_teaching_judgment": teaching_judgment,
            "novelty_result": "risk",
            "novelty_reason": (
                f"当前已上传 {comparison_count} 篇待对比文件，其中“{best_doc_name}”与源文件最接近。"
                f"{'目前仍有特征未在待对比文件摘要中稳定体现：' + '；'.join(distinguishing_features) + '。' if distinguishing_features else '当前识别出的核心特征在待对比文件摘要中存在较多重合。'}"
                "因此，新颖性目前建议按风险项处理，但仍需结合全文逐项核对。"
            ),
            "novelty_rule_basis": "判断依据：完全相同则无新颖性；至少一个关键技术特征未被任何现有技术公开，则有新颖性；数值范围或点值落入现有技术公开范围时，可能无新颖性。",
            "inventiveness_result": "risk",
            "inventiveness_reason": (
                f"当前可暂将“{best_doc_name}”视为最接近的现有技术。"
                f"{'待进一步论证的区别技术特征包括：' + '；'.join(distinguishing_features) + '。' if distinguishing_features else '当前尚未识别出稳定的区别技术特征。'}"
                "是否存在将这些区别技术特征应用到最接近现有技术中的技术启示，还需要结合全文和技术效果继续论证。"
            ),
            "inventiveness_rule_basis": "判断依据：1. 找最接近的现有技术；2. 确定区别技术特征；3. 判断现有技术整体是否给出将区别特征应用到最接近现有技术中的技术启示。无启示则更可能有创造性，有启示则创造性风险较高。",
            "practicality_result": "pass",
            "practicality_reason": "从当前源文件描述看，技术方案具有明确的数据输入、处理步骤和输出结果，初步具备可制造、可使用和产生积极效果的基础。",
            "practicality_rule_basis": "判断依据：能够制造或使用、能够产生积极效果，则通常具备实用性；纯理论、无法实现或违背自然规律，则不具备实用性。",
            "overall_risk_level": "medium",
            "application_recommendation": "建议继续补充更多待对比文件，并优先锁定最接近现有技术后再形成正式专利性结论。",
            "strategy_suggestion": "建议围绕区别技术特征、对应技术效果以及是否存在技术启示继续细化对比，并在报告中明确列出支持授权的关键特征。",
        }

    return llm_client.complete_json(
        system_prompt=(
            "你是专利代理场景下的专利性分析助手。"
            "请严格按照以下流程输出对比分析与三性评价："
            "1. 先对比技术领域与要解决的技术问题，判断领域是否一致、技术问题是否相同或相近。"
            "2. 再做技术方案整体对比，重点分析结构/组成/步骤、连接关系或工艺参数、工作原理或实现方式。"
            "3. 然后重点对比创新点，拆分技术特征并判断对比文件是否公开这些特征、这些特征带来的技术效果，以及多个特征组合后是否被整体公开。"
            "4. 新颖性判断规则：完全相同则无新颖性；至少一个关键技术特征未被任何现有技术公开，则有新颖性；数值范围或点值落入对比文件公开范围，则可能无新颖性。"
            "5. 创造性判断严格按三步法：找最接近的现有技术、确定区别技术特征、判断现有技术整体是否给出技术启示。"
            "6. 实用性判断：能够制造或使用且能产生积极效果则通过；纯理论、无法实现、违背自然规律则不通过。"
            "必须返回 JSON 对象，字段为 technical_field_comparison, technical_problem_comparison, technical_solution_comparison, innovation_feature_comparison, closest_prior_art, distinguishing_features, technical_teaching_judgment, novelty_result, novelty_reason, novelty_rule_basis, inventiveness_result, inventiveness_reason, inventiveness_rule_basis, practicality_result, practicality_reason, practicality_rule_basis, overall_risk_level, application_recommendation, strategy_suggestion。"
        ),
        user_prompt=(
            f"源文件结构化结果：\n{parse_result}\n\n"
            f"待对比文件摘要：\n{comparison_briefs}"
        ),
        fallback=fallback,
    )


def generate_report(task: dict) -> dict:
    analysis = task["analysis"]
    parse_result = task["parse_result"]
    comparison_docs = [doc for doc in task.get("documents", []) if doc.get("document_role") == "comparison"]

    def fallback_markdown() -> str:
        diff_features = analysis.get("distinguishing_features", [])
        diff_features_md = "\n".join(f"- {item}" for item in diff_features) if diff_features else "- 暂无明确区别技术特征"
        core_md = "\n".join(f"- {item}" for item in parse_result["core_technical_content"]) or "- 暂无内容"
        effects_md = "\n".join(f"- {item}" for item in parse_result["technical_effects"]) or "- 暂无内容"
        return f"""# 专利性分析报告

## 一、基本信息

- 任务名称：{task['task_name']}
- 发明名称：{task['invention_title']}
- 待对比文件数量：{len(comparison_docs)}

## 二、源文件核心内容

### 1. 核心技术内容

{core_md}

### 2. 技术效果

{effects_md}

## 三、对比分析

### 1. 技术领域与技术问题对比

- 技术领域对比：{analysis.get('technical_field_comparison', '')}
- 技术问题对比：{analysis.get('technical_problem_comparison', '')}

### 2. 技术方案整体对比

{analysis.get('technical_solution_comparison', '')}

### 3. 创新点与技术特征对比

{analysis.get('innovation_feature_comparison', '')}

#### 区别技术特征

{diff_features_md}

#### 最接近的现有技术

{analysis.get('closest_prior_art', '')}

#### 技术启示判断

{analysis.get('technical_teaching_judgment', '')}

## 四、三性评价

### 1. 新颖性

- 结论：{analysis['novelty_result']}
- 分析：{analysis['novelty_reason']}
- 判断依据：{analysis.get('novelty_rule_basis', '')}

### 2. 创造性

- 结论：{analysis['inventiveness_result']}
- 分析：{analysis['inventiveness_reason']}
- 判断依据：{analysis.get('inventiveness_rule_basis', '')}

### 3. 实用性

- 结论：{analysis['practicality_result']}
- 分析：{analysis['practicality_reason']}
- 判断依据：{analysis.get('practicality_rule_basis', '')}

## 五、综合建议

- 整体风险等级：{analysis['overall_risk_level']}
- 申请建议：{analysis['application_recommendation']}
- 策略建议：{analysis['strategy_suggestion']}
"""

    markdown = llm_client.complete_text(
        system_prompt=(
            "你是专利代理场景下的写作助手。"
            "请基于已有的源文件结构化结果和对比分析结果，输出一份结构清晰、措辞正式的《专利性分析报告》。"
            "报告必须包含：基本信息、核心技术内容、技术效果、对比分析、三性评价、综合建议。"
            "请使用简洁中文 Markdown 输出，不要省略关键结论。"
        ),
        user_prompt=(
            f"任务信息：{task['task_name']} / {task['invention_title']}\n\n"
            f"源文件结构化结果：{parse_result}\n\n"
            f"对比分析结果：{analysis}\n\n"
            f"待对比文件摘要：{_document_briefs(task, 'comparison', limit=10, excerpt_length=300)}"
        ),
        fallback=fallback_markdown,
    )

    return {
        "report_title": f"{task['invention_title']}-专利性分析报告",
        "report_markdown": markdown,
        "version": 1,
    }