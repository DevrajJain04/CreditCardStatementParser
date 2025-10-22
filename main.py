from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from logging_config import setup_logging
import logging
from parser_manager import parse_statement_from_stream
import anyio

# Initialize logging as early as possible
setup_logging()
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Sure Credit Card Parser Backend",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def health():
    return "Looks good"

@app.post("/upload")
async def upload_pdf(pdf: UploadFile = File(...)):
    logger.info("/upload invoked: filename=%s content_type=%s", pdf.filename, pdf.content_type)
    filename = (pdf.filename or "").strip()
    if not filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=422, detail="Only PDF files are allowed")
    
    if pdf.content_type != 'application/pdf':
        raise HTTPException(status_code=422, detail="Invalid file type. Only PDF files are allowed")
    # Run synchronous PDF parsing in a worker thread to avoid blocking the event loop
    logger.debug("Dispatching parse_statement_from_stream to worker thread")
    result = await anyio.to_thread.run_sync(parse_statement_from_stream, pdf.file)
    logger.info("Parsing completed: issuer=%s source=%s", result.get("issuer"), result.get("source"))
    return {"status": "PDF received and processed successfully", "data": result}

