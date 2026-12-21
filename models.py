"""Common data shapes for LossGuard AI.

Every POS adapter converts its data into these models, so the
detection rules never need to know which POS it came from.

Money is stored in whole cents: $12.50 is 1250.
Never add fields for full card numbers, CVVs or PINs.
"""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import List, Literal, Optional

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


def dollars_to_cents(amount: float) -> int:
    """Convert the dollar amounts main.py uses (40.5) to cents (4050)."""
    cents = Decimal(str(amount)) * 100
    return int(cents.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


class StrictModel(BaseModel):
    # Reject unknown fields, so something like "card_number" can't slip in.
    model_config = ConfigDict(extra="forbid")


class CardTransaction(StrictModel):
    """One payment, refund, void or change. A split sale has several."""

    transaction_id: str = Field(min_length=1)
    sale_id: str = Field(min_length=1)  # links split payments together
    original_transaction_id: Optional[str] = None  # for refunds, voids, changes

    source: Literal["simulator", "square", "clover", "toast", "verifone", "ncr"]
    store_id: str = Field(min_length=1)  # same meaning as in POSEvent
    register_id: str = Field(min_length=1)  # same meaning as in POSEvent
    employee_id: Optional[str] = None

    type: Literal["sale", "refund", "void", "adjustment"]
    tender: Literal["card", "cash", "gift_card", "other"]
    status: Literal["approved", "declined", "pending"]

    amount_cents: int = Field(ge=0)  # total charged or refunded, including tip
    tip_cents: int = Field(default=0, ge=0)  # the tip part of amount_cents

    card_brand: Optional[str] = None
    card_last4: Optional[str] = Field(default=None, pattern=r"^\d{4}$")
    card_fingerprint: Optional[str] = None  # processor's ID for the same card
    auth_code: Optional[str] = None
    processor_reference: Optional[str] = None  # used to match settlement

    occurred_at: AwareDatetime  # must include a time zone


class SettlementLine(StrictModel):
    processor_reference: str = Field(min_length=1)
    type: Literal["sale", "refund"]
    amount_cents: int = Field(ge=0)
    card_last4: Optional[str] = Field(default=None, pattern=r"^\d{4}$")
    auth_code: Optional[str] = None


class SettlementBatch(StrictModel):
    batch_id: str = Field(min_length=1)
    processor: str
    store_id: str = Field(min_length=1)
    business_date: date
    closed_at: AwareDatetime
    lines: List[SettlementLine]