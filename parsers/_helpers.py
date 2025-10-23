import re
from typing import List, Optional

_MONTH_MAP = {
    "JAN": "01",
    "FEB": "02",
    "MAR": "03",
    "APR": "04",
    "MAY": "05",
    "JUN": "06",
    "JUL": "07",
    "AUG": "08",
    "SEP": "09",
    "SEPT": "09",
    "OCT": "10",
    "NOV": "11",
    "DEC": "12",
}

_DATE_PATTERN = re.compile(
    r"\b(\d{1,2}[\-/]\d{1,2}[\-/]\d{2,4}|\d{1,2}[.]\d{1,2}[.]\d{2,4}|\d{1,2}\s+[A-Za-z]{3,}\s+\d{2,4})\b",
    re.IGNORECASE,
)
_DECIMAL_AMOUNT = re.compile(r"-?\d[\d,]*\.\d{2}")
_INTEGER_AMOUNT = re.compile(r"-?\d[\d,]*")


def normalize_date(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    candidate = raw.strip().replace("\u2013", "-").replace("\u2014", "-")
    candidate = re.sub(r"\s+", " ", candidate)
    numeric = re.fullmatch(r"(\d{1,2})[\-/](\d{1,2})[\-/](\d{2,4})", candidate)
    dotted = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{2,4})", candidate)
    textual = re.fullmatch(r"(\d{1,2})\s+([A-Za-z]{3,})\s+(\d{2,4})", candidate)

    if numeric:
        day, month, year = numeric.groups()
    elif dotted:
        day, month, year = dotted.groups()
    elif textual:
        day, mon, year = textual.groups()
        mon_key = mon.strip().upper()[:3]
        month = _MONTH_MAP.get(mon_key)
        if not month:
            return None
    else:
        return None

    if len(year) == 2:
        year = f"20{year}"
    day = day.zfill(2)
    month = month.zfill(2)
    return f"{day}/{month}/{year}"


def extract_dates(text: str) -> List[str]:
    results: List[str] = []
    if not text:
        return results
    for match in _DATE_PATTERN.finditer(text):
        norm = normalize_date(match.group(1))
        if norm and norm not in results:
            results.append(norm)
    return results


def clean_amount(raw: str) -> Optional[str]:
    cleaned = raw.strip()
    if not cleaned:
        return None
    cleaned = cleaned.replace("Dr", "").replace("Cr", "")
    cleaned = cleaned.replace("dr", "").replace("cr", "")
    cleaned = cleaned.replace("₹", "").replace("Rs.", "").replace("INR", "")
    cleaned = cleaned.replace("r ", "").replace(" r", "")
    cleaned = cleaned.replace("Rs", "")
    cleaned = re.sub(r"[^0-9,.-]", "", cleaned)
    if cleaned.count(".") > 1:
        parts = cleaned.split(".")
        cleaned = "".join(parts[:-1]) + "." + parts[-1]
    cleaned = cleaned.lstrip(".")
    return cleaned or None


def extract_amounts(text: str) -> List[str]:
    if not text:
        return []
    matches = _DECIMAL_AMOUNT.findall(text)
    if not matches:
        matches = _INTEGER_AMOUNT.findall(text)
    results: List[str] = []
    for m in matches:
        cleaned = clean_amount(m)
        if cleaned and cleaned not in results:
            results.append(cleaned)
    return results


def find_card_last4(text: str, hints: Optional[List[str]] = None) -> Optional[str]:
    hints = hints or []
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    hint_lower = [h.lower() for h in hints]
    for line in lines:
        lower = line.lower()
        if hint_lower and not any(h in lower for h in hint_lower):
            continue
        digits = re.findall(r"\d", line)
        if digits:
            candidate = "".join(digits)
            if len(candidate) >= 4:
                return candidate[-4:].rjust(4, "0")
    masked = re.search(r"\b\d{4}\s+[Xx*]{2,}\s+[Xx*]{2,}\s+(\d{3,4})\b", text)
    if masked:
        return masked.group(1).rjust(4, "0")
    masked = re.search(r"\b\d{6}\*{6}(\d{4})\b", text)
    if masked:
        return masked.group(1)
    masked = re.search(r"\b\d{4}\*{4}(\d{4})\b", text)
    if masked:
        return masked.group(1)
    for line in lines:
        if "x" in line.lower() or "*" in line:
            digits = re.findall(r"\d", line)
            if digits and len(digits) >= 4:
                return "".join(digits)[-4:].rjust(4, "0")
    return None


def derive_period_from_transactions(lines: List[str]) -> Optional[str]:
    transaction_dates: List[str] = []
    pattern = re.compile(r"^(\d{2}[./]\d{2}[./]\d{2,4})")
    for line in lines:
        stripped = line.strip()
        match = pattern.match(stripped)
        if not match:
            continue
        norm = normalize_date(match.group(1))
        if norm:
            transaction_dates.append(norm)
    if transaction_dates:
        start = transaction_dates[0]
        end = transaction_dates[-1]
        return f"{start} - {end}"
    return None
