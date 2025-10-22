import re
from google import genai
from dotenv import load_dotenv
import os
import logging
from typing import Any, Dict
from schema import NERResponse
logger = logging.getLogger(__name__)

load_dotenv()

class GeminiNERService:
    """
    Concrete NER service that uses Gemini to extract entities and guarantees
    the response conforms to the NERResponse schema via JSON schema constraints.
    """

    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set in the environment")

        self.client = genai.Client(api_key=api_key)

        # JSON Schema that mirrors schema.NERResponse
        self.response_schema: Dict[str, Any] = {
            "type": "object",
            "properties": {
                "issuer_name": {"type": "string"},
                "card_last_4_digits": {"type": "string"},
                "total_balance_due": {"type": "number"},
                "payment_due_date": {"type": "string", "format": "date"},
                "statement_period": {"type": "string"},
            },
            "required": [
                "issuer_name",
                "card_last_4_digits",
                "total_balance_due",
                "payment_due_date",
                "statement_period",
            ],
        }

    def extract_entities(self, text: str) -> NERResponse:
        """Call Gemini with a JSON schema to force a strict JSON response.

        Returns a validated NERResponse instance.
        """
        logger.info("GeminiNERService.extract_entities: text_chars=%d", len(text))
        prompt = (
            "You are an information extraction assistant. Read the given credit card "
            "statement text and extract ONLY the following fields if exists and nothing else: "
            "issuer_name, card_last_4_digits, total_balance_due, payment_due_date, statement_period. "
            "payment_due_date must be in YYYY-MM-DD format. total_balance_due must be a number. "
            "Return ONLY valid JSON conforming to the provided JSON schema. Do not include markdown.\n\n"
            f"Text:\n{text}"
        )

        # Use response_mime_type + response_schema to force well-formed JSON
        logger.debug("Gemini prompt chars=%d", len(prompt))
        response = self.client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[prompt],
            config={
                "temperature": 0,
                "response_mime_type": "application/json",
                "response_schema": self.response_schema,
            },
        )

        # Extract the raw JSON string from the response across possible SDK shapes
        raw_json: str
        if hasattr(response, "text") and isinstance(response.text, str):
            raw_json = response.text
        elif hasattr(response, "candidates") and response.candidates:
            # Fallback for older/newer SDK variants
            candidate = response.candidates[0]
            parts = getattr(getattr(candidate, "content", None), "parts", None)
            if parts and getattr(parts[0], "text", None):
                raw_json = parts[0].text
            else:
                # Last resort: stringify
                raw_json = str(response)
        else:
            raw_json = str(response)

        logger.debug("Gemini raw_json chars=%d", len(raw_json))
        # Validate and coerce to our pydantic schema
        result = NERResponse.model_validate_json(raw_json)
        logger.info("GeminiNERService.extract_entities: validation OK: issuer=%s due=%s",
                    getattr(result, "issuer_name", None), getattr(result, "payment_due_date", None))
        return result

class RegexNERService:
    """
    A simple regex-based NER service for testing or fallback.
    """

    def extract_entities(self, text: str) -> NERResponse:
        #implement
        

        pattern = r"(?P<issuer_name>.+?)\nCard Number: (?P<card_last_4_digits>\d{4})\nTotal Balance Due: \$(?P<total_balance_due>\d+\.\d{2})\nPayment Due Date: (?P<payment_due_date>\d{4}-\d{2}-\d{2})\nStatement Period: (?P<statement_period>.+)"
        match = re.search(pattern, text, re.DOTALL)

        if match:
            return NERResponse.model_validate(match.groupdict())

        # Fallback if no match is found
        return NERResponse.model_validate({})

class NERService:
    """
    Simple facade to match existing usage: NERService.extract_entities(text)
    """

    _impl = None

    @staticmethod
    def extract_entities(text: str) -> NERResponse:
        if NERService._impl is None:
            NERService._impl = GeminiNERService()
        return NERService._impl.extract_entities(text)
