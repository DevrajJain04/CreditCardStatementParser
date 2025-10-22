import re
import logging
from typing import Dict, List, Optional
logger = logging.getLogger(__name__)

# Manually configurable anchors for ICICI Bank
KEYWORDS: Dict[str, List[str]] = {
    "card_last4": ["Card ending", "Card No.", "Card Number", "Account ending"],
    "statement_period": ["Statement Period", "Billing Period", "Cycle Date"],
    "payment_due_date": ["Payment Due Date", "Due Date"],
    "total_balance": ["Total Amount Due", "Outstanding Balance", "New Balance"],
    "minimum_due": ["Minimum Amount Due", "Minimum Due", "Min. Due"],
}


def _search_value(text: str, anchor: str) -> Optional[str]:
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

    logger.info("ICICI parse started: text_chars=%d", len(text))
    for field, anchors in keywords.items():
        for anchor in anchors:
            val = _search_value(text, anchor)
            if val:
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
    logger.info("ICICI parse complete: %s", data)
    return data
