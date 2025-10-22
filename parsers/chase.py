import re
import logging
from typing import Dict, List, Optional
logger = logging.getLogger(__name__)

# Manually configurable anchors for Chase
KEYWORDS: Dict[str, List[str]] = {
    "card_last4": ["Account ending in", "Card ending", "Acct #", "Card No.", "Card Number"],
    "statement_period": ["Statement Period", "Billing Cycle", "Cycle Date"],
    "payment_due_date": ["Payment Due Date", "Due Date"],
    "total_balance": ["Total Balance", "Outstanding Balance", "New Balance"],
    "minimum_due": ["Minimum Payment Due", "Min. Due", "Minimum Due"],
}


def _search_value(text: str, anchor: str) -> Optional[str]:
    # Generic capture after anchor; includes common currencies, commas, decimals, dates
    pattern = rf"{re.escape(anchor)}\s*[:\-–]?\s*([\w\s,.$₹€£\-\/]+)"
    m = re.search(pattern, text, re.IGNORECASE)
    if m:
        val = m.group(1).strip()
        logger.debug("Anchor matched: '%s' -> '%s'", anchor, val)
        return val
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
    for field, anchors in keywords.items():
        for anchor in anchors:
            val = _search_value(text, anchor)
            if val:
                # Light post-processing for last4
                if field == "card_last4":
                    last4 = re.search(r"(\d{4})(?!\d)", val)
                    if last4:
                        data[field] = last4.group(1)
                        logger.debug("Field '%s' resolved to '%s'", field, data[field])
                        break
                else:
                    data[field] = val
                    logger.debug("Field '%s' resolved to '%s'", field, val)
                    break
        if data.get(field) is None:
            logger.debug("Field '%s' not found via anchors %s", field, anchors)
    logger.info("CHASE parse complete: %s", data)
    return data
