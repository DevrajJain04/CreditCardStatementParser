from pydantic import BaseModel, Field
from datetime import date
from typing import Optional

class NERResponse(BaseModel):
    """
    Holds the extracted data from a credit card statement.
    """
    issuer_name: str = Field(
        ..., 
        description="The name of the card issuer (e.g., Chase, American Express, Citi)."
    )
    card_last_4_digits: str = Field(
        ..., 
        description="The last four digits of the credit card number."
    )
    total_balance_due: float = Field(
        ..., 
        description="The total balance or amount due."
    )
    payment_due_date: date = Field(
        ..., 
        description="The date the payment is due (YYYY-MM-DD)."
    )
    statement_period: str = Field(
        ..., 
        description="The billing cycle as a string (e.g., '10/01/2025 - 10/31/2025')."
    )

    class Config:
        from_attributes = True