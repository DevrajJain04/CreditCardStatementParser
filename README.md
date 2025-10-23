# Credit Card Statement Parser Service

A FastAPI microservice that extracts structured billing data from credit card statement PDFs. It ships with issuer-specific regex parsers, stores results in SQLite, and can optionally fall back to Google Gemini for fields the rules cannot resolve.

## Features

- Upload a credit-card statement PDF and capture issuer, statement period, due dates, balances, and last four digits.
- Pluggable parser modules for popular issuers (Axis, HDFC, ICICI, SBI, American Express, Chase, Deutsche Kreditbank, IDFC First, Syndicate).
- Automatic issuer detection, per-user statement history, and optional LLM fallback when `GEMINI_API_KEY` is provided.
- SQLite persistence (`ccs.db`) created alongside the package on startup.

## Prerequisites

- Python 3.10 or later (3.11+ recommended).
- A virtual environment manager such as `venv` or `conda`.
- Poppler tools are **not** required (uses `pdfplumber`).
- Optional: Google Gemini API key for LLM fallback.

## Installation

```bash
# Clone (or copy) this project if you have not already
cd /path/to/CreditCardStatementParser

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r CCSParser/requirements.txt
```

If you plan to use the LLM fallback, expose your key before starting the `server:

```bash
export GEMINI_API_KEY="your-google-gemini-key"
```

## Running the API

```bash
uvicorn CCSParser.app:app --reload
```

- The service listens on `http://127.0.0.1:8000` by default.
- On startup, `ccs.db` is created in `CCSParser/` (SQLite); tables appear automatically.
- Interactive docs: visit `http://127.0.0.1:8000/docs` for Swagger UI.

## API Overview

### `GET /`

Simple health probe returning `{"status": "looks good doesn't it?"}`.

### `POST /create_user`

Creates a user record. Accepts `name`, `email`, and `password` as query parameters (or form fields). Returns a `UserResponse` with the generated ID.

Example:

```
POST /create_user?name=Alice&email=alice@example.com&password=secret
```

### `POST /upload`

Accepts a multipart-form upload containing a PDF.

- **Fields**
  - `pdf`: the statement file (required, `application/pdf`).
  - `user_id`: optional query field (defaults to `1`).
- **Response**: `StatementResponse` containing parsed fields plus metadata.

`curl` example:

```bash
curl -X POST \
  -F "pdf=@~/Statements/hdfc.pdf" \
  "http://127.0.0.1:8000/upload?user_id=1"
```

### `GET /user/{user_id}`

Fetch a single user by ID.

### `GET /user/{user_id}/statements`

Returns all statements associated with a user, sorted by insertion order.

All responses use Pydantic models defined in `models.py` and include `source` (`"regex"`, `"llm"`, or `"mixed"`) so you can track how each field was derived.

## Parser Architecture

- `parser_manager.py` orchestrates PDF text extraction, issuer detection, parser invocation, and LLM fallback.
- Individual issuer modules live in `parsers/`. Each exposes a `parse(text: str) -> Dict[str, Optional[str]]` function and `KEYWORDS` anchors.
- To support a new issuer:
  1. Add a module under `parsers/` (consider using an existing one as a template).
  2. Export `KEYWORDS` and a `parse` function that returns the required fields.
  3. Map the issuer in `ISSUER_MAP` inside `parser_manager.py`.

## Local Development Tips

- Configure logging via the `LOGGING` environment variable or standard Python logging handlers if you need more visibility (`logging.basicConfig(level=logging.INFO)` is a good start).
- When running scripts directly (e.g., `python CCSParser/app.py`), the module adjusts `sys.path` to load package imports.
- Delete `CCSParser/ccs.db` between test runs if you need a clean slate.

## Troubleshooting

- **`ImportError: attempted relative import with no known parent package`**: start the app via `uvicorn CCSParser.app:app` or run from the repository root so package imports resolve. The module includes a fallback for direct invocation, but running from the root avoids path issues.
- **`GEMINI_API_KEY not set` warnings**: optional; the service falls back to regex-only parsing.
- **Parsing gaps**: check `parser_manager.py` logs. If required fields stay empty, either extend the regex parser or enable the LLM fallback.

Happy parsing!
