import re
import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# Anchors tailored for Deutsche Kreditbank AG (Lufthansa Miles & More Credit Card)
# Text cues seen include:
# - "Miles & More Credit Card: 5234 00XX XXXX 3161" (extract last 4)
# - "Ihre Abrechnung vom 09.11.2023 bis 08.12.2023" (statement period)
# - Payment due often appears as "Fällig am" or "Zahlung fällig am"
# - Totals: "Zu zahlender Betrag", "Gesamtbetrag", "Rechnungsbetrag"
# - Minimum due: "Mindestzahlungsbetrag", "Mindestbetrag"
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
    # Capture only until end-of-line to avoid spanning paragraphs
    pattern = rf"{re.escape(anchor)}\s*[:\-–]?\s*([^\n\r]+)"
    m = re.search(pattern, text, re.IGNORECASE)
    if m:
        val = m.group(1).strip()
        logger.debug("Anchor matched: '%s' -> '%s'", anchor, val)
        return val
    return None


def _postprocess_statement_period(raw: str) -> str:
    # Normalize German 'vom DD.MM.YYYY bis DD.MM.YYYY' to 'DD.MM.YYYY - DD.MM.YYYY'
    m = re.search(r"(\d{1,2}[./-]\d{1,2}[./-]\d{2,4}).{0,10}bis\s*(\d{1,2}[./-]\d{1,2}[./-]\d{2,4})",
                  raw, re.IGNORECASE)
    if m:
        return f"{m.group(1)} - {m.group(2)}"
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

    # Try a strong pattern for card last4 first if present anywhere
    # Example: 'Miles & More Credit Card: 5234 00XX XXXX 3161'
    last4_any = re.search(r"Miles\s*&\s*More\s*Credit\s*Card\s*[:\-]?\s*[\dXx\s]+(\d{4})(?!\d)", text)
    if last4_any:
        data["card_last4"] = last4_any.group(1)
        logger.debug("Card last4 (direct pattern) -> %s", data["card_last4"])

    for field, anchors in keywords.items():
        # Skip anchors for last4 if already resolved by direct pattern
        if field == "card_last4" and data.get("card_last4"):
            continue
        for anchor in anchors:
            val = _search_value(text, anchor)
            if val:
                if field == "card_last4":
                    # Look for trailing 4 digits (skip masked sections like XX)
                    last4 = re.search(r"(\d{4})(?!\d)", val)
                    if last4:
                        data[field] = last4.group(1)
                        logger.debug("Field '%s' resolved to '%s'", field, data[field])
                        break
                elif field == "statement_period":
                    norm = _postprocess_statement_period(val)
                    data[field] = norm
                    logger.debug("Field '%s' resolved to '%s'", field, norm)
                    break
                elif field == "payment_due_date":
                    # Extract a date like 15.12.23 or 15.12.2023 from the captured value
                    dm = re.search(r"(\d{1,2}[.\-/]\d{1,2}[.\-/]\d{2,4})", val)
                    data[field] = dm.group(1) if dm else val
                    logger.debug("Field '%s' resolved to '%s'", field, data[field])
                    break
                else:
                    data[field] = val
                    logger.debug("Field '%s' resolved to '%s'", field, val)
                    break
        if data.get(field) is None:
            logger.debug("Field '%s' not found via anchors %s", field, anchors)

    # As a final fallback for last4, scan the whole text for a masked card pattern
    if not data["card_last4"]:
        m = re.search(r"\b(?:\d{4}\s+)?(?:XX{2,}|\*{2,})[\sXx*]*\d{4}\b.*?(\d{4})(?!\d)", text)
        if m:
            data["card_last4"] = m.group(1)
            logger.debug("Field 'card_last4' resolved via global masked scan -> '%s'", data["card_last4"])

    logger.info("DEUTSCHE (DKB) parse complete: %s", data)
    return data
