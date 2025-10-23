import logging
import re
from typing import Dict, List, Optional

from ._helpers import extract_amounts, extract_dates, find_card_last4, normalize_date

logger = logging.getLogger(__name__)

KEYWORDS: Dict[str, List[str]] = {
    "card_last4": ["Card Number"],
    "statement_period": ["Statement Period"],
    "payment_due_date": ["Payment Due Date"],
    "total_balance": ["Total Amount Due"],
    "minimum_due": ["Minimum Amount Due"],
}


def _extract_statement_period(text: str) -> Optional[str]:
    match = re.search(
        r"Statement Period.*?From[:\s]*([\d/.-]+)\s*To[:\s]*([\d/.-]+)",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    if not match:
        return None
    start = normalize_date(match.group(1))
    end = normalize_date(match.group(2))
    if start and end:
        return f"{start} - {end}"
    return None


def _extract_top_summary(lines: List[str]) -> Dict[str, Optional[str]]:
    result: Dict[str, Optional[str]] = {
        "payment_due_date": None,
        "total_balance": None,
        "minimum_due": None,
    }
    for idx, line in enumerate(lines):
        lower = line.lower()
        if "statement date" in lower and "payment due date" in lower:
            window = " ".join(lines[idx + 1 : idx + 3])
            dates = extract_dates(window)
            if len(dates) >= 2:
                result["payment_due_date"] = dates[1]
            break
    for idx, line in enumerate(lines):
        lower = line.lower()
        if "total amount due" in lower and "minimum amount due" in lower:
            block = " ".join(lines[idx + 1 : idx + 3])
            amounts = extract_amounts(block)
            if amounts:
                result["total_balance"] = amounts[0]
            if len(amounts) >= 2:
                result["minimum_due"] = amounts[1]
            break
    return result


def parse(text: str, keywords: Dict[str, List[str]] = KEYWORDS) -> Dict[str, Optional[str]]:
    data: Dict[str, Optional[str]] = {
        "card_last4": None,
        "statement_period": None,
        "payment_due_date": None,
        "total_balance": None,
        "minimum_due": None,
    }

    logger.info("IDFC FIRST parse started: text_chars=%d", len(text))
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    data["card_last4"] = find_card_last4(text, ["card number"])
    if data["card_last4"]:
        logger.debug("Card last4 resolved -> %s", data["card_last4"])

    period = _extract_statement_period(text)
    if period:
        data["statement_period"] = period
        logger.debug("Statement period resolved -> %s", period)

    summary = _extract_top_summary(lines)
    for key in ("payment_due_date", "total_balance", "minimum_due"):
        if summary.get(key):
            data[key] = summary[key]
            logger.debug("%s resolved -> %s", key, data[key])

    logger.info("IDFC FIRST parse complete: %s", data)
    return data
