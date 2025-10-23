import logging
from typing import Dict, List, Optional

from ._helpers import (
    derive_period_from_transactions,
    extract_amounts,
    extract_dates,
    find_card_last4,
)

logger = logging.getLogger(__name__)

KEYWORDS: Dict[str, List[str]] = {
    "card_last4": ["Card Account Number", "Credit Card No"],
    "statement_period": ["Statement Period"],
    "payment_due_date": ["Payment Due Date"],
    "total_balance": ["Total Payment Due"],
    "minimum_due": ["Minimum Payment Due"],
}


def _extract_payment_summary(lines: List[str]) -> Dict[str, Optional[str]]:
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
        if "total payment due" in lower and "minimum payment due" in lower:
            block = " ".join(lines[idx : idx + 3])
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

    logger.info("SYNDICATE parse started: text_chars=%d", len(text))
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    data["card_last4"] = find_card_last4(text, ["card account number", "credit card no"])
    if data["card_last4"]:
        logger.debug("Card last4 resolved -> %s", data["card_last4"])

    summary = _extract_payment_summary(lines)
    for key in ("payment_due_date", "total_balance", "minimum_due"):
        if summary.get(key):
            data[key] = summary[key]
            logger.debug("%s resolved -> %s", key, data[key])

    period = derive_period_from_transactions(lines)
    if period:
        data["statement_period"] = period
        logger.debug("Statement period resolved via transactions -> %s", period)

    logger.info("SYNDICATE parse complete: %s", data)
    return data
