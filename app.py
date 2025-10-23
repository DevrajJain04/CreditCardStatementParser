from __future__ import annotations

from collections.abc import Generator

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

try:
    from . import database, models
    from .parser_manager import parse_statement_from_stream
except ImportError:  # pragma: no cover - allows running via "python app.py"
    import importlib
    import sys
    from pathlib import Path

    package_dir = Path(__file__).resolve().parent
    project_root = package_dir.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    database = importlib.import_module("CCSParser.database")
    models = importlib.import_module("CCSParser.models")
    parse_statement_from_stream = importlib.import_module("CCSParser.parser_manager").parse_statement_from_stream


app = FastAPI(
    title="CCS Parser",
    description="Backend service to parse credit card statements",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    database.init_db()


def get_db() -> Generator[Session, None, None]:
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def health() -> dict[str, str]:
    return {"status": "looks good doesn't it?"}


@app.post("/upload", response_model=models.StatementResponse)
def upload_file(
    pdf: UploadFile = File(...),
    user_id: int = 1,
    db: Session = Depends(get_db),
):
    if pdf.content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(status_code=422, detail="Only PDF files are supported")

    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    pdf.file.seek(0)
    payload = parse_statement_from_stream(pdf.file)

    statement = models.StatementData(
        user_id=user.id,
        issuer=payload.issuer,
        card_last_4=payload.card_last_4,
        statement_period=payload.statement_period,
        payment_due_date=payload.payment_due_date,
        total_balance=payload.total_balance,
        minimum_due=payload.minimum_due,
        source=payload.source,
    )

    db.add(statement)
    db.commit()
    db.refresh(statement)

    return models.StatementResponse.model_validate(statement)


@app.post("/create_user", response_model=models.UserResponse)
def create_user(name: str, email: str, password: str, db: Session = Depends(get_db)):
    user = models.User(name=name, email=email, password=password)
    db.add(user)
    db.commit()
    db.refresh(user)
    return models.UserResponse.model_validate(user)


@app.get("/user/{user_id}", response_model=models.UserResponse)
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return models.UserResponse.model_validate(user)


@app.get("/user/{user_id}/statements", response_model=list[models.StatementResponse])
def get_user_statements(user_id: int, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return [models.StatementResponse.model_validate(stmt) for stmt in user.statements]


