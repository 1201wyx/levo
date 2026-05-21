import re


_FULLWIDTH_TO_HALFWIDTH = str.maketrans(
    {
        "，": ",",
        "。": ".",
        "！": "!",
        "？": "?",
        "；": ";",
        "：": ":",
        "（": "(",
        "）": ")",
        "【": "[",
        "】": "]",
        "《": "<",
        "》": ">",
        "“": '"',
        "”": '"',
        "‘": "'",
        "’": "'",
        "—": "-",
        "～": "~",
        "…": "...",
        "、": ",",
    }
)


def _normalize_text(s: str) -> str:
    s = (s or "").replace("\r\n", "\n").replace("\r", "\n")
    s = s.translate(_FULLWIDTH_TO_HALFWIDTH)
    s = s.replace("\u3000", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n[ \t]+", "\n", s)
    return s.strip()


def _is_mostly_chinese(s: str) -> bool:
    if not s:
        return False
    total = 0
    zh = 0
    for ch in s:
        if ch.isspace():
            continue
        total += 1
        if "\u4e00" <= ch <= "\u9fff":
            zh += 1
    if total == 0:
        return False
    return (zh / total) >= 0.35


def _split_paragraphs(s: str) -> list[str]:
    s = _normalize_text(s)
    if not s:
        return []
    parts = [p.strip() for p in re.split(r"\n\s*\n+", s) if p.strip()]
    if len(parts) >= 2:
        return parts
    lines = [x.strip() for x in s.splitlines() if x.strip()]
    if not lines:
        return []
    if len(lines) <= 4:
        return [" ".join(lines)]
    buckets = 4
    size = max(1, (len(lines) + buckets - 1) // buckets)
    out: list[str] = []
    for i in range(0, len(lines), size):
        out.append(" ".join(lines[i : i + size]).strip())
    return [x for x in out if x]


def _clean_section_content(text: str, is_chinese: bool) -> str:
    s = _normalize_text(text)
    s = s.replace("[", "").replace("]", "").replace(";", " ")
    s = re.sub(r"\s+", " ", s).strip()
    if not s:
        return ""
    if is_chinese:
        s = re.sub(r"[.,!?;:]+$", "", s).strip()
        s = re.sub(r"[，。！？；：]+$", "", s).strip()
        s = re.sub(r"[,，]+$", "", s).strip()
        s = re.sub(r"[.]+$", "", s).strip()
    else:
        s = re.sub(r"[;]+$", "", s).strip()
        if not s.endswith(".") and not s.endswith("!") and not s.endswith("?"):
            s += "."
    return s


def process_to_levo_format(raw_gemma_lyrics: str, is_chinese: bool | None = None) -> str:
    raw = _normalize_text(raw_gemma_lyrics)
    if is_chinese is None:
        is_chinese = _is_mostly_chinese(raw)
    paragraphs = _split_paragraphs(raw)
    if not paragraphs:
        return "[intro-short] ; [verse] 继续写下去 ; [chorus] 继续唱下去 ; [outro-short] ;"

    sections: list[str] = ["[intro-short] ;"]
    for i, para in enumerate(paragraphs):
        tag = "[chorus]" if (i % 2 == 1) else "[verse]"
        content = _clean_section_content(para, bool(is_chinese))
        if not content:
            continue
        sections.append(f"{tag} {content} ;")

    if len(sections) == 1:
        sections.append("[verse] 继续写下去 ;")
        sections.append("[chorus] 继续唱下去 ;")

    insert_at = 1 + max(0, (len(sections) - 1) // 2)
    sections.insert(insert_at, "[inst-short] ;")
    sections.append("[outro-short] ;")
    return " ".join(sections)

