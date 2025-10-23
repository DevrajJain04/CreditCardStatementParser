import logging
import re
from typing import Dict, List, Optional

from ._helpers import (
    clean_amount,
    derive_period_from_transactions,
    extract_amounts,
    extract_dates,
    find_card_last4,
)

logger = logging.getLogger(__name__)

KEYWORDS: Dict[str, List[str]] = {
    "card_last4": ["Card No", "Card Number"],
    "statement_period": ["Statement Period"],
    "payment_due_date": ["Payment Due Date"],
    "total_balance": ["Total Dues"],
    "minimum_due": ["Minimum Amount Due"],
}


def _extract_summary(lines: List[str]) -> Dict[str, Optional[str]]:
    result: Dict[str, Optional[str]] = {
        "total_balance": None,
        "minimum_due": None,
        "payment_due_date": None,
    }
    for idx, line in enumerate(lines):
        if "payment due date" not in line.lower():
            continue
        window = " ".join(lines[idx : idx + 5])
        dates = extract_dates(window)
        if dates:
            result["payment_due_date"] = dates[0]
        raw_amounts = re.findall(r"-?\d[\d,]*\.\d{2}", window)
        cleaned_amounts = [clean_amount(val) for val in raw_amounts]
        cleaned_amounts = [val for val in cleaned_amounts if val]
        if cleaned_amounts:
            result["total_balance"] = cleaned_amounts[0]
            if len(cleaned_amounts) >= 2:
                result["minimum_due"] = cleaned_amounts[1]
        elif not result["total_balance"] or not result["minimum_due"]:
            amounts = extract_amounts(window)
            if amounts:
                result["total_balance"] = result["total_balance"] or amounts[0]
                if len(amounts) >= 2 and not result["minimum_due"]:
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

    logger.info("HDFC parse started: text_chars=%d", len(text))
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    data["card_last4"] = find_card_last4(text, ["card no", "card number"])
    if data["card_last4"]:
        logger.debug("Card last4 resolved -> %s", data["card_last4"])

    period = derive_period_from_transactions(lines)
    if period:
        data["statement_period"] = period
        logger.debug("Statement period resolved via transactions -> %s", period)

    summary = _extract_summary(lines)
    for key in ("payment_due_date", "total_balance", "minimum_due"):
        if summary.get(key) and not data.get(key):
            data[key] = summary[key]
            logger.debug("%s resolved -> %s", key, data[key])

    logger.info("HDFC parse complete: %s", data)
    return data
