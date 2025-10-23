from __future__ import annotations

import importlib
import json
import logging
import re
from typing import IO, Any, Dict, List, Optional

import httpx
import pdfplumber
from dotenv import load_dotenv

from .models import StatementPayload

load_dotenv()
logger = logging.getLogger(__name__)

ISSUER_MAP: Dict[str, str] = {
    "American Express": "amex",
    "Axis Bank": "axis",
    "Chase": "chase",
    "Deutsche Kreditbank": "deutsche",
    "Flipkart Axis Bank": "axis",
    "HDFC": "hdfc",
    "ICICI Bank": "icici",
    "IDFC FIRST": "idfcfirst",
    "IDFC FIRST Bank": "idfcfirst",
    "Miles & More Credit Card": "deutsche",
    "SBI Card": "sbi",
    "Syndicate Bank": "syndicate",
}

REQUIRED_FIELDS = [
    "card_last4",
    "statement_period",
    "payment_due_date",
    "total_balance",
]

FIELD_PATTERNS: Dict[str, List[str]] = {
    "card_last4": ["account number", "acct #", "card number", "card ending"],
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


def _normalize_for_match(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def identify_issuer(text: str) -> str:
    logger.debug("identify_issuer: text_length=%d", len(text))
    normalized_text = f" {_normalize_for_match(text)} "
    for name, key in ISSUER_MAP.items():
        norm_name = _normalize_for_match(name)
        if not norm_name:
            continue
        token = f" {norm_name} "
        if token in normalized_text:
            logger.info("Issuer identified: %s -> %s", name, key)
            return key
    logger.warning("Issuer unknown; defaulting to 'unknown'")
    return "unknown"


def _extract_text_from_stream(stream: IO[bytes]) -> str:
    logger.info("Extracting text from uploaded PDF")
    stream.seek(0)
    pages: List[str] = []
    with pdfplumber.open(stream) as pdf:
        for idx, page in enumerate(pdf.pages):
            txt = page.extract_text() or ""
            logger.debug("Page %d extracted chars=%d", idx + 1, len(txt))
            pages.append(txt)
    result = "\n".join(pages)
    logger.info("Extraction complete: total_chars=%d", len(result))
    return result


def _import_parser_module(issuer_key: str):
    if issuer_key in {
        "amex",
        "axis",
        "chase",
        "deutsche",
        "hdfc",
        "icici",
        "idfcfirst",
        "sbi",
        "syndicate",
    }:
        module_name = f"{__package__}.parsers.{issuer_key}" if __package__ else f"parsers.{issuer_key}"
        logger.info("Importing parser module: %s", module_name)
        return importlib.import_module(module_name)
    return None


def _parse_with_module(text: str, module) -> Dict[str, Optional[str]]:
    logger.debug("Parsing with module: %s", getattr(module, "__name__", str(module)))
    return module.parse(text, getattr(module, "KEYWORDS", {}))


def _build_llm_context(text: str, fields: List[str]) -> str:
    lines = text.splitlines()
    if not lines:
        return text[:LLM_CONTEXT_MAX_CHARS]

    relevant_indices: set[int] = set()
    for field in fields or REQUIRED_FIELDS:
        patterns = FIELD_PATTERNS.get(field, [])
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
    return snippet[:LLM_CONTEXT_MAX_CHARS] if snippet else text[:LLM_CONTEXT_MAX_CHARS]


def _missing_required_fields(data: Dict[str, Optional[str]]) -> list[str]:
    return [k for k in REQUIRED_FIELDS if data.get(k) in (None, "")]


def _fallback_llm(text: str, data: Dict[str, Optional[str]]) -> Dict[str, Optional[str]]:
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

        logger.info("Invoking LLM fallback for fields: %s", ", ".join(missing_fields))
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
            contents=prompt,
            config={
                "temperature": 0,
                "response_mime_type": "application/json",
                "response_schema": response_schema,
            },
        )

        raw = resp.text if hasattr(resp, "text") and isinstance(resp.text, str) else str(resp)
        logger.debug("LLM raw length: %d", len(raw))
        llm_data: Dict[str, Any] = json.loads(raw)
        for key in [
            "card_last4",
            "statement_period",
            "payment_due_date",
            "total_balance",
            "minimum_due",
        ]:
            if not data.get(key) and llm_data.get(key):
                data[key] = str(llm_data[key]).strip()
        return data
    except ImportError:
        logger.warning("google.generativeai is not installed. Skipping LLM fallback.")
        return data
    except Exception as exc:  # pragma: no cover - logging path
        if "Name or service not known" in str(exc) or isinstance(exc, httpx.ConnectError):
            logger.warning(
                "LLM fallback failed due to a network connection error. Check internet/DNS settings"
            )
            logger.debug("Underlying network error: %s", exc)
        else:
            logger.exception("LLM fallback failed: %s", exc)
        return data


def _finalize_payload(issuer_name: str, data: Dict[str, Optional[str]]) -> StatementPayload:
    missing = _missing_required_fields(data)
    if missing:
        raise ValueError(f"Unable to extract required fields: {', '.join(missing)}")

    minimum_due = data.get("minimum_due") or None
    return StatementPayload(
        issuer=issuer_name,
        card_last_4=str(data["card_last4"]),
        statement_period=str(data["statement_period"]),
        payment_due_date=str(data["payment_due_date"]),
        total_balance=str(data["total_balance"]),
        minimum_due=minimum_due,
        source=str(data.get("source", "regex")),
    )


def _parse_text(text: str) -> StatementPayload:
    logger.info("Begin parse_text: text_chars=%d", len(text))
    issuer_key = identify_issuer(text)
    issuer_name = next((name for name, key in ISSUER_MAP.items() if key == issuer_key), "Unknown")
    logger.debug("Issuer selected: key=%s name=%s", issuer_key, issuer_name)

    data: Dict[str, Optional[str]] = {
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

    previous_values = {k: data.get(k) for k in REQUIRED_FIELDS}
    if _missing_required_fields(data):
        data = _fallback_llm(text, data)
        filled = [
            key
            for key in REQUIRED_FIELDS
            if data.get(key) and data.get(key) != previous_values.get(key)
        ]
        if filled and not _missing_required_fields(data):
            data["source"] = "llm"
        elif filled:
            data["source"] = "mixed"

    payload = _finalize_payload(issuer_name, data)
    logger.info("parse_text complete: issuer=%s source=%s", payload.issuer, payload.source)
    return payload


def parse_statement_from_stream(stream: IO[bytes]) -> StatementPayload:
    text = _extract_text_from_stream(stream)
    return _parse_text(text)


def parse_statement_from_path(path: str) -> StatementPayload:
    with open(path, "rb") as handle:
        return parse_statement_from_stream(handle)
