import json
import importlib
from typing import Dict, Optional, IO, Any, List
import logging
from dotenv import load_dotenv
import pdfplumber
import httpx

load_dotenv()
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

FIELD_PATTERNS: Dict[str, List[str]] = {
    "card_last4": [
        "account number",
        "account ending",
        "acct #",
        "card number",
        "card ending",
        "kartennummer",
        "servicekarten",
        "kreditkarte",
    ],
    "statement_period": [
        "statement period",
        "billing period",
        "cycle date",
        "opening/closing date",
        "abrechnungszeitraum",
        "abrechnung",
        "periode",
    ],
    "payment_due_date": [
        "payment due date",
        "payment due",
        "due date",
        "due by",
        "fällig",
        "fälligen",
        "fälligkeitsdatum",
    ],
    "total_balance": [
        "new balance",
        "total balance",
        "balance due",
        "amount due",
        "total amount due",
        "zu zahlender betrag",
        "gesamtbetrag",
    ],
    "minimum_due": [
        "minimum payment due",
        "minimum due",
        "min. due",
        "minimum amount due",
        "mindestzahlungsbetrag",
        "mindestens zu zahlen",
    ],
}

LLM_CONTEXT_MAX_CHARS = 6000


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


def _build_llm_context(text: str, fields: List[str]) -> str:
    lines = text.splitlines()
    if not lines:
        return text[:LLM_CONTEXT_MAX_CHARS]

    fields_to_scan = fields or REQUIRED_FIELDS
    relevant_indices = set()

    for field in fields_to_scan:
        patterns = FIELD_PATTERNS.get(field, [])
        if not patterns:
            continue
        for idx, line in enumerate(lines):
            lower_line = line.lower()
            if any(pattern in lower_line for pattern in patterns):
                for offset in range(-2, 3):
                    rel_idx = idx + offset
                    if 0 <= rel_idx < len(lines):
                        relevant_indices.add(rel_idx)

    if not relevant_indices:
        return text[:LLM_CONTEXT_MAX_CHARS]

    selected_lines = [lines[i] for i in sorted(relevant_indices)]
    snippet = "\n".join(selected_lines).strip()
    if len(snippet) > LLM_CONTEXT_MAX_CHARS:
        snippet = snippet[:LLM_CONTEXT_MAX_CHARS]
    return snippet or text[:LLM_CONTEXT_MAX_CHARS]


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
    missing_fields = _missing_required_fields(data)
    if not missing_fields:
        logger.info("LLM fallback invoked with no missing fields; skipping")
        return data

    try:
        from google import genai
        import os

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            logger.info("GEMINI_API_KEY not set; skipping LLM fallback")
            return data

        context_snippet = _build_llm_context(text, missing_fields)
        snippet_lines = context_snippet.count("\n") + 1 if context_snippet else 0
        coverage_pct = (len(context_snippet) / max(1, len(text))) * 100

        logger.info(
            "Invoking LLM fallback for fields: %s",
            ", ".join(missing_fields),
        )
        logger.debug(
            "LLM context prepared: chars=%d lines=%d (~%.1f%% of original)",
            len(context_snippet),
            snippet_lines,
            coverage_pct,
        )

        client = genai.Client(api_key=api_key)
        response_schema = {
            "type": "object",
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

        missing_list = ", ".join(missing_fields)
        prompt = (
            "Extract the following credit card statement fields from the provided text snippets.\n"
            f"Fields to populate: {missing_list}. If a value is not present, return an empty string.\n"
            "Respond with ONLY valid JSON using this exact shape:\n"
            "{\n  \"card_last4\": \"\",\n  \"statement_period\": \"\",\n  \"payment_due_date\": \"\",\n  \"total_balance\": \"\",\n  \"minimum_due\": \"\"\n}\n\n"
            "Use the snippets below and do not add commentary.\n"
            f"Snippets:\n<<<\n{context_snippet}\n>>>"
        )

        logger.debug("Sending prompt to LLM: chars=%d", len(prompt))
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=f"{prompt}",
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
    except ImportError:
        logger.warning("google.generativeai is not installed. Skipping LLM fallback.")
        return data
    except Exception as e:
        # Capture network errors specifically for a cleaner log message.
        if "Name or service not known" in str(e) or isinstance(e, httpx.ConnectError):
            logger.warning(
                "LLM fallback failed due to a network connection error. "
                "Please check your internet connection and DNS settings."
            )
            logger.debug("Underlying network error: %s", e)
        else:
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
