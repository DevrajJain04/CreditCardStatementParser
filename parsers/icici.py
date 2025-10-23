import logging
import re
from typing import Dict, List, Optional

from ._helpers import extract_amounts, extract_dates, find_card_last4, normalize_date

logger = logging.getLogger(__name__)

KEYWORDS: Dict[str, List[str]] = {
    "card_last4": ["Card Number", "Card Account"],
    "statement_period": ["Statement Period"],
    "payment_due_date": ["Due Date"],
    "total_balance": ["Total Amount Due", "Your Total Amount Due"],
    "minimum_due": ["Minimum Amount Due"],
}


def _extract_statement_period(text: str) -> Optional[str]:
    match = re.search(
        r"Statement Period\s*[:\-]?\s*From\s*([\d/.-]+)\s*to\s*([\d/.-]+)",
        text,
        re.IGNORECASE,
    )
    if not match:
        return None
    start = normalize_date(match.group(1))
    end = normalize_date(match.group(2))
    if start and end:
        return f"{start} - {end}"
    return None


def _extract_amounts_from_summary(lines: List[str]) -> Dict[str, Optional[str]]:
    result: Dict[str, Optional[str]] = {"total_balance": None, "minimum_due": None}
    for idx, line in enumerate(lines):
        lower = line.lower()
        if "statement date" in lower and "minimum amount due" in lower:
            block = " ".join(lines[idx + 1 : idx + 3])
            values = extract_amounts(block)
            if values:
                if len(values) >= 1:
                    result["minimum_due"] = values[0]
                if len(values) >= 2:
                    result["total_balance"] = values[1]
            break
    return result


def _extract_due_date(lines: List[str]) -> Optional[str]:
    for idx, line in enumerate(lines):
        if "due date" not in line.lower():
            continue
        window = " ".join(lines[idx : idx + 3])
        dates = extract_dates(window)
        if dates:
            return dates[0]
    return None


def parse(text: str, keywords: Dict[str, List[str]] = KEYWORDS) -> Dict[str, Optional[str]]:
    data: Dict[str, Optional[str]] = {
        "card_last4": None,
        "statement_period": None,
        "payment_due_date": None,
        "total_balance": None,
        "minimum_due": None,
    }

    logger.info("ICICI parse started: text_chars=%d", len(text))
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    data["card_last4"] = find_card_last4(text, ["card number", "card account"])
    if data["card_last4"]:
        logger.debug("Card last4 resolved -> %s", data["card_last4"])

    period = _extract_statement_period(text)
    if period:
        data["statement_period"] = period
        logger.debug("Statement period resolved -> %s", period)

    if not data["payment_due_date"]:
        due = _extract_due_date(lines)
        if due:
            data["payment_due_date"] = due
            logger.debug("Payment due date resolved -> %s", due)

    amounts = _extract_amounts_from_summary(lines)
    if amounts["minimum_due"] and not data["minimum_due"]:
        data["minimum_due"] = amounts["minimum_due"]
        logger.debug("Minimum due resolved -> %s", data["minimum_due"])
    if amounts["total_balance"] and not data["total_balance"]:
        data["total_balance"] = amounts["total_balance"]
        logger.debug("Total balance resolved -> %s", data["total_balance"])

    logger.info("ICICI parse complete: %s", data)
    return data
