import logging
import re
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

KEYWORDS: Dict[str, List[str]] = {
    "card_last4": [
        "Miles & More Credit Card",
        "Kartennummer",
        "Karten-Nr.",
        "Kreditkarte",
    ],
    "statement_period": [
        "Ihre Abrechnung vom",
        "Abrechnungszeitraum",
    ],
    "payment_due_date": [
        "Fällig am",
        "Zahlung fällig am",
        "Fälligkeitsdatum",
        "Den fälligen Betrag ziehen wir am",
    ],
    "total_balance": [
        "Zu zahlender Betrag",
        "Gesamtbetrag",
        "Gesamtbetrag der Abrechnung",
        "Rechnungsbetrag",
        "Neuer Saldo",
    ],
    "minimum_due": [
        "Mindestzahlungsbetrag",
        "Mindestbetrag",
        "Mind. zu zahlender Betrag",
    ],
}


def _search_value(text: str, anchor: str) -> Optional[str]:
    pattern = rf"{re.escape(anchor)}\s*[:\-–]?\s*([^\n\r]+)"
    match = re.search(pattern, text, re.IGNORECASE)
    if match:
        value = match.group(1).strip()
        logger.debug("Anchor matched: '%s' -> '%s'", anchor, value)
        return value
    return None


def _postprocess_statement_period(raw: str) -> str:
    match = re.search(
        r"(\d{1,2}[./-]\d{1,2}[./-]\d{2,4}).{0,10}bis\s*(\d{1,2}[./-]\d{1,2}[./-]\d{2,4})",
        raw,
        re.IGNORECASE,
    )
    if match:
        return f"{match.group(1)} - {match.group(2)}"
    return raw


def parse(text: str, keywords: Dict[str, List[str]] = KEYWORDS) -> Dict[str, Optional[str]]:
    data: Dict[str, Optional[str]] = {
        "card_last4": None,
        "statement_period": None,
        "payment_due_date": None,
        "total_balance": None,
        "minimum_due": None,
    }

    logger.info("DEUTSCHE (DKB) parse started: text_chars=%d", len(text))

    last4_any = re.search(
        r"Miles\s*&\s*More\s*Credit\s*Card\s*[:\-]?\s*[\dXx\s]+(\d{4})(?!\d)",
        text,
    )
    if last4_any:
        data["card_last4"] = last4_any.group(1)
        logger.debug("Card last4 (direct pattern) -> %s", data["card_last4"])

    for field, anchors in keywords.items():
        if field == "card_last4" and data.get("card_last4"):
            continue
        for anchor in anchors:
            value = _search_value(text, anchor)
            if value:
                if field == "card_last4":
                    last4 = re.search(r"(\d{4})(?!\d)", value)
                    if last4:
                        data[field] = last4.group(1)
                        logger.debug("Field '%s' resolved to '%s'", field, data[field])
                        break
                elif field == "statement_period":
                    normalized = _postprocess_statement_period(value)
                    data[field] = normalized
                    logger.debug("Field '%s' resolved to '%s'", field, normalized)
                    break
                elif field == "payment_due_date":
                    date_match = re.search(r"(\d{1,2}[.\-/]\d{1,2}[.\-/]\d{2,4})", value)
                    data[field] = date_match.group(1) if date_match else value
                    logger.debug("Field '%s' resolved to '%s'", field, data[field])
                    break
                else:
                    data[field] = value
                    logger.debug("Field '%s' resolved to '%s'", field, value)
                    break
        if data.get(field) is None:
            logger.debug("Field '%s' not found via anchors %s", field, anchors)

    if not data["card_last4"]:
        match = re.search(r"\b(?:\d{4}\s+)?(?:XX{2,}|\*{2,})[\sXx*]*\d{4}\b.*?(\d{4})(?!\d)", text)
        if match:
            data["card_last4"] = match.group(1)
            logger.debug("Field 'card_last4' resolved via global masked scan -> '%s'", data["card_last4"])

    logger.info("DEUTSCHE (DKB) parse complete: %s", data)
    return data
