import json
import importlib
from typing import Dict, Optional, IO, Any
import logging

import pdfplumber

logger = logging.getLogger(__name__)

# Lightweight issuer mapping and detection
ISSUER_MAP: Dict[str, str] = {
    "Chase": "chase",
    "American Express": "amex",
    "HDFC": "hdfc",
    "SBI Card": "sbi",
    "ICICI Bank": "icici",
    # Deutsche Kreditbank AG (Lufthansa Miles & More Credit Card)
    "Deutsche Kreditbank": "deutsche",
    "Miles & More Credit Card": "deutsche",
}

REQUIRED_FIELDS = [
    "card_last4",
    "statement_period",
    "payment_due_date",
    "total_balance",
    "minimum_due",
]


def identify_issuer(text: str) -> str:
    logger.debug("identify_issuer: text_length=%d", len(text))
    t = text.lower()
    for name, key in ISSUER_MAP.items():
        if name.lower() in t:
            logger.info("Issuer identified: %s -> %s", name, key)
            return key
    logger.warning("Issuer unknown; defaulting to 'unknown'")
    return "unknown"


def _extract_text_with_pdfplumber_from_path(path: str) -> str:
    logger.info("Extracting text from path: %s", path)
    pages = []
    with pdfplumber.open(path) as pdf:
        for idx, page in enumerate(pdf.pages):
            txt = page.extract_text() or ""
            logger.debug("Page %d extracted chars=%d", idx + 1, len(txt))
            pages.append(txt)
    result = "\n".join(pages)
    logger.info("Extraction complete: total_chars=%d", len(result))
    return result


def _extract_text_with_pdfplumber_from_stream(stream: IO[bytes]) -> str:
    logger.info("Extracting text from stream")
    pages = []
    stream.seek(0)
    with pdfplumber.open(stream) as pdf:
        for idx, page in enumerate(pdf.pages):
            txt = page.extract_text() or ""
            logger.debug("Page %d extracted chars=%d", idx + 1, len(txt))
            pages.append(txt)
    result = "\n".join(pages)
    logger.info("Extraction complete: total_chars=%d", len(result))
    return result


def _import_parser_module(issuer_key: str):
    if issuer_key in {"chase", "amex", "hdfc", "sbi", "icici", "deutsche"}:
        module_name = f"parsers.{issuer_key}"
        logger.info("Importing parser module: %s", module_name)
        return importlib.import_module(module_name)
    return None


def _parse_with_module(text: str, module) -> Dict[str, Optional[str]]:
    # Each module exposes parse(text, keywords)
    logger.debug("Parsing with module: %s", getattr(module, "__name__", str(module)))
    result = module.parse(text, getattr(module, "KEYWORDS", {}))
    logger.debug("Parser result: %s", result)
    return result


def _missing_required_fields(data: Dict[str, Optional[str]]) -> list[str]:
    return [k for k in REQUIRED_FIELDS if data.get(k) in (None, "")]


def _has_missing_fields(data: Dict[str, Optional[str]]) -> bool:
    missing = _missing_required_fields(data)
    if missing:
        logger.warning("Missing fields detected: %s", ", ".join(missing))
    else:
        logger.info("All required fields present")
    return bool(missing)


def _fallback_llm(text: str, data: Dict[str, Optional[str]]) -> Dict[str, Optional[str]]:
    """Fallback using a JSON-mode LLM. Uses Google Gemini via response_schema to avoid
    adding extra dependencies. Fills only missing fields and returns merged data."""
    try:
        from google import genai
        import os

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return data

        logger.info("Invoking LLM fallback for missing fields")
        client = genai.Client(api_key=api_key)
        response_schema = {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "card_last4": {"type": "string"},
                "statement_period": {"type": "string"},
                "payment_due_date": {"type": "string"},
                "total_balance": {"type": "string"},
                "minimum_due": {"type": "string"},
            },
            "required": [
                "card_last4",
                "statement_period",
                "payment_due_date",
                "total_balance",
                "minimum_due",
            ],
        }

        prompt = (
            "Extract the following 5 fields from the provided credit card statement text:\n"
            "1. Card last 4 digits\n2. Statement period\n3. Payment due date\n"
            "4. Total balance\n5. Minimum payment due\n\n"
            "Return ONLY a valid JSON object with these keys:\n"
            "{\n  \"card_last4\": \"\",\n  \"statement_period\": \"\",\n  \"payment_due_date\": \"\",\n  \"total_balance\": \"\",\n  \"minimum_due\": \"\"\n}\n"
            f"Text:\n<<<\n{text}\n>>>"
        )

        logger.debug("Sending prompt to LLM: chars=%d", len(prompt))
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            content=prompt,
            config={
                "temperature": 0,
                "response_mime_type": "application/json",
                "response_schema": response_schema,
            },
        )

        # Extract text safely
        if hasattr(resp, "text") and isinstance(resp.text, str):
            raw = resp.text
        else:
            raw = str(resp)
        logger.debug("LLM raw length: %d", len(raw))
        llm_data: Dict[str, Any] = json.loads(raw)
        filled = []
        for k in [
            "card_last4",
            "statement_period",
            "payment_due_date",
            "total_balance",
            "minimum_due",
        ]:
            if not data.get(k) and llm_data.get(k):
                data[k] = str(llm_data[k]).strip()
                filled.append(k)
        if filled:
            logger.info("LLM filled missing fields: %s", ", ".join(filled))
        return data
    except Exception as e:
        logger.exception("LLM fallback failed: %s", e)
        return data


def parse_statement(pdf_path: str) -> Dict[str, Optional[str]]:
    text = _extract_text_with_pdfplumber_from_path(pdf_path)
    return _parse_text(text)


def parse_statement_from_stream(stream: IO[bytes]) -> Dict[str, Optional[str]]:
    text = _extract_text_with_pdfplumber_from_stream(stream)
    return _parse_text(text)


def _parse_text(text: str) -> Dict[str, Optional[str]]:
    logger.info("Begin parse_text: text_chars=%d", len(text))
    issuer_key = identify_issuer(text)
    issuer_name = next((name for name, key in ISSUER_MAP.items() if key == issuer_key), "Unknown")
    logger.debug("Issuer selected: key=%s name=%s", issuer_key, issuer_name)

    data: Dict[str, Optional[str]] = {
        "issuer": issuer_name,
        "card_last4": None,
        "statement_period": None,
        "payment_due_date": None,
        "total_balance": None,
        "minimum_due": None,
        "source": "regex",
    }

    module = _import_parser_module(issuer_key)
    if module:
        parsed = _parse_with_module(text, module)
        data.update(parsed)

    missing_before = _missing_required_fields(data)
    if missing_before:
        logger.warning("Missing fields detected: %s", ", ".join(missing_before))
        previous_values = {k: data.get(k) for k in REQUIRED_FIELDS}
        data = _fallback_llm(text, data)
        missing_after = _missing_required_fields(data)
        filled_fields = [
            k
            for k in REQUIRED_FIELDS
            if data.get(k) and data.get(k) != previous_values.get(k)
        ]

        if filled_fields:
            logger.info("LLM provided values for: %s", ", ".join(filled_fields))
            data["source"] = "llm" if not missing_after else "mixed"
        else:
            logger.info("LLM fallback inactive or returned no new values")

        if missing_after:
            logger.warning("Missing fields remain after fallback: %s", ", ".join(missing_after))
        else:
            logger.info("All required fields present")
    else:
        logger.info("All required fields present; LLM fallback not required")

    logger.info("parse_text complete: issuer=%s source=%s", data.get("issuer"), data.get("source"))
    return data
