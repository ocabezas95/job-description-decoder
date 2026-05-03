import re
from typing import List


def clean_job_description(text: str) -> str:
    """Normalize job posting text while preserving readable section breaks."""
    if text is None:
        return ""

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"[ \t]+", " ", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    normalized = re.sub(r"^[\s\-*•]+", "", normalized, flags=re.MULTILINE)
    return normalized.strip()


def split_sentences(text: str) -> List[str]:
    cleaned = clean_job_description(text)
    parts = re.split(r"(?<=[.!?])\s+|\n+", cleaned)
    return [part.strip(" -") for part in parts if len(part.strip()) > 8]


def normalize_key(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())
