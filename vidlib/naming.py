import re
from vidlib.db import VALID_TYPES

MONTH_MAP = {
    "jan": "01", "feb": "02", "mar": "03", "apr": "04", "may": "05", "jun": "06",
    "jul": "07", "aug": "08", "sep": "09", "oct": "10", "nov": "11", "dec": "12",
}

VIDLIB_PATTERN = re.compile(
    r"^(\d{8})-(" + "|".join(VALID_TYPES) + r")-(.+?)(\.\w+)$"
)


def generate_filename(date: str, video_type: str, slug: str, ext: str) -> str:
    date_compact = date.replace("-", "")
    if not ext.startswith("."):
        ext = f".{ext}"
    return f"{date_compact}-{video_type}-{slug}{ext}"


def parse_filename(filename: str) -> dict | None:
    m = VIDLIB_PATTERN.match(filename)
    if not m:
        return None
    d = m.group(1)
    return {
        "date": f"{d[:4]}-{d[4:6]}-{d[6:8]}",
        "type": m.group(2),
        "slug": m.group(3),
        "ext": m.group(4),
    }


def extract_date_from_name(filename: str) -> str | None:
    m = re.match(r"^(\d{4})(\d{2})(\d{2})", filename)
    if m and 1900 <= int(m.group(1)) <= 2100:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.search(r"Recording\s+(\d{4})(\d{2})(\d{2})\d{6}", filename)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.search(r"(\w{3})\s+(\d{1,2}),?\s+(\d{4})", filename, re.IGNORECASE)
    if m:
        month = MONTH_MAP.get(m.group(1).lower()[:3])
        if month:
            return f"{m.group(3)}-{month}-{int(m.group(2)):02d}"
    return None


def sanitize_slug(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    text = re.sub(r"[\s]+", "-", text.strip())
    text = re.sub(r"-+", "-", text)
    text = text[:50].rstrip("-")
    return text
