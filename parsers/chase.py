import re
import logging
from typing import Dict, List, Optional
logger = logging.getLogger(__name__)

# Manually configurable anchors for Chase
KEYWORDS: Dict[str, List[str]] = {
    "card_last4": [
        "Account Number",
        "Account ending in",
        "Card ending",
        "Acct #",
        "Card No.",
        "Card Number",
    ],
    "statement_period": [
        "Opening/Closing Date",
        "Statement Period",
        "Billing Cycle",
        "Cycle Date",
    ],
    "payment_due_date": [
        "Payment Due Date",
        "Due Date",
    ],
    "total_balance": [
        "New Balance",
        "Total Balance",
        "Outstanding Balance",
    ],
    "minimum_due": [
        "Minimum Payment Due",
        "Min. Due",
        "Minimum Due",
    ],
}


def _search_value(text: str, anchor: str) -> Optional[str]:
    # Capture the trailing portion after the anchor; pick the last occurrence to avoid header noise
    pattern = rf"{re.escape(anchor)}\s*[:\-–]?\s*([^\n\r]+)"
    matches = list(re.finditer(pattern, text, re.IGNORECASE))
    if not matches:
        return None
    val = matches[-1].group(1).strip()
    logger.debug("Anchor matched: '%s' -> '%s'", anchor, val)
    return val if val else None


def _normalize_statement_period(raw: str) -> str:
    match = re.search(r"(\d{2}[\/\-]\d{2}[\/\-]\d{2,4}).*?(\d{2}[\/\-]\d{2}[\/\-]\d{2,4})", raw)
    if match:
        return f"{match.group(1)} - {match.group(2)}"
    return raw


def _pick_candidate(candidates: List[str], value_type: str) -> Optional[str]:
    for candidate in candidates:
        cleaned = candidate.strip()
        if not cleaned:
            continue
        if value_type == "digits4":
            digits = re.sub(r"\D", "", cleaned)
            if len(digits) >= 4:
                return digits[-4:]
        elif value_type == "currency":
            match = re.search(r"\$[\d,]+(?:\.\d{2})?", cleaned)
            if match:
                return match.group(0)
        elif value_type == "date":
            match = re.search(r"\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}", cleaned)
            if match:
                return match.group(0)
        elif value_type == "range":
            matches = re.findall(r"\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}", cleaned)
            if len(matches) >= 2:
                return f"{matches[0]} - {matches[1]}"
    return None


def _extract_from_lines(lines: List[str], anchor: str, value_type: str) -> Optional[str]:
    pattern = re.compile(re.escape(anchor), re.IGNORECASE)
    for idx, original_line in enumerate(lines):
        match = pattern.search(original_line)
        if not match:
            continue
        candidates: List[str] = []
        remainder = original_line[match.end():].strip(" :\t-–")
        if remainder:
            candidates.append(remainder)
        # Look ahead a few lines for possible values (handles layouts with line breaks)
        for offset in range(1, 5):
            if idx + offset >= len(lines):
                break
            candidate = lines[idx + offset].strip()
            if candidate:
                candidates.append(candidate)
        choice = _pick_candidate(candidates, value_type)
        if choice:
            return choice
    return None


def parse(text: str, keywords: Dict[str, List[str]] = KEYWORDS) -> Dict[str, Optional[str]]:
    data: Dict[str, Optional[str]] = {
        "card_last4": None,
        "statement_period": None,
        "payment_due_date": None,
        "total_balance": None,
        "minimum_due": None,
    }

    logger.info("CHASE parse started: text_chars=%d", len(text))
    lines = text.splitlines()

    value_types: Dict[str, str] = {
        "card_last4": "digits4",
        "statement_period": "range",
        "payment_due_date": "date",
        "total_balance": "currency",
        "minimum_due": "currency",
    }

    for field, anchors in keywords.items():
        value_type = value_types.get(field, "generic")
        for anchor in anchors:
            val = _extract_from_lines(lines, anchor, value_type)
            if val:
                if field == "statement_period":
                    val = _normalize_statement_period(val)
                data[field] = val
                logger.debug("Field '%s' resolved via line scan to '%s'", field, val)
                break
        if data.get(field) is not None:
            continue
        for anchor in anchors:
            val = _search_value(text, anchor)
            if not val:
                continue
            if field == "card_last4":
                digits = re.sub(r"\D", "", val)
                if len(digits) >= 4:
                    data[field] = digits[-4:]
                    logger.debug("Field '%s' resolved via fallback to '%s'", field, data[field])
                    break
            elif field == "statement_period":
                normalized = _normalize_statement_period(val)
                data[field] = normalized
                logger.debug("Field '%s' resolved via fallback to '%s'", field, normalized)
                break
            elif field in {"payment_due_date", "total_balance", "minimum_due"}:
                data[field] = val
                logger.debug("Field '%s' resolved via fallback to '%s'", field, val)
                break
        if data.get(field) is None:
            logger.debug("Field '%s' not found via anchors %s", field, anchors)
    logger.info("CHASE parse complete: %s", data)
    return data
