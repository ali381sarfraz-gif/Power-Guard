"""Fake card sales and settlement batches, with problems planted on purpose.

Store, register and cashier IDs match index.html.
"""

import random
from datetime import date, datetime, timedelta, timezone

from models import CardTransaction, SettlementBatch, SettlementLine

REGISTERS = ["DT001-R1", "DT001-R2", "RS002-R1", "RS002-R2", "HW003-R1", "LK004-R1"]
CASHIERS = {
    "DT001": ["C-101", "C-102"],
    "RS002": ["C-201", "C-202"],
    "HW003": ["C-301", "C-302"],
    "LK004": ["C-401", "C-402"],
}
US_EASTERN = timezone(timedelta(hours=-5))  # winter time only


def generate(business_date=date(2026, 12, 21), seed=1):
    """Return (transactions, batches, planted). Same seed, same data."""
    rng = random.Random(seed)
    day = datetime(business_date.year, business_date.month, business_date.day,
                   8, 0, tzinfo=US_EASTERN)
    txns, planted = [], {}
    lines = {store: [] for store in CASHIERS}

    def add(register, minute, amount, kind="sale", tender="card",
            original=None, sale_id=None, last4=None, settle=True):
        number = len(txns) + 1
        store = register.split("-")[0]
        is_card = tender == "card"
        if is_card and last4 is None:
            last4 = f"{rng.randint(0, 9999):04d}"
        t = CardTransaction(
            transaction_id=f"T{number:04d}",
            sale_id=sale_id or f"S{number:04d}",
            original_transaction_id=original,
            source="simulator",
            store_id=store,
            register_id=register,
            employee_id=rng.choice(CASHIERS[store]),
            type=kind,
            tender=tender,
            status="approved",
            amount_cents=amount,
            card_last4=last4 if is_card else None,
            card_fingerprint=f"FP-{last4}" if is_card else None,
            processor_reference=f"PR-{number:04d}" if is_card else None,
            occurred_at=day + timedelta(minutes=minute),
        )
        txns.append(t)
        if is_card and settle and kind in ("sale", "refund"):
            lines[store].append(SettlementLine(
                processor_reference=t.processor_reference, type=kind,
                amount_cents=amount, card_last4=last4))
        return t

    # 1. Normal sales, including one honest card + cash split
    for register in REGISTERS:
        for _ in range(10):
            add(register, rng.randint(0, 700), rng.randint(300, 9000))
    add("LK004-R1", 100, 2000, sale_id="SPLIT-OK")
    add("LK004-R1", 100, 1500, tender="cash", sale_id="SPLIT-OK")

    # 2. Planted problems
    t = add("DT001-R1", 120, 6500, settle=False)
    planted["approved_but_not_settled"] = t.transaction_id

    lines["DT001"].append(SettlementLine(
        processor_reference="PR-GHOST", type="sale",
        amount_cents=4200, card_last4="9911"))
    planted["settled_but_not_in_pos"] = "PR-GHOST"

    t = add("DT001-R2", 200, 5400, kind="refund")
    planted["refund_without_sale"] = t.transaction_id

    sale = add("RS002-R1", 210, 7800, last4="1111")
    t = add("RS002-R1", 260, 7800, kind="refund", last4="2222",
            original=sale.transaction_id)
    planted["refund_to_different_card"] = t.transaction_id

    sale = add("RS002-R2", 220, 4600)
    t = add("RS002-R2", 300, 4600, kind="refund", tender="cash",
            original=sale.transaction_id)
    planted["cash_refund_for_card_sale"] = t.transaction_id

    add("HW003-R1", 330, 3999, last4="3333")
    t = add("HW003-R1", 331, 3999, last4="3333")
    planted["duplicate_charge"] = t.transaction_id

    sale = add("HW003-R1", 340, 8800, settle=False)
    t = add("HW003-R1", 385, 8800, kind="void", original=sale.transaction_id)
    planted["late_void"] = t.transaction_id

    sale = add("LK004-R1", 400, 5000, settle=False)
    t = add("LK004-R1", 460, 3000, kind="adjustment",  # new, lower total
            original=sale.transaction_id, last4=sale.card_last4)
    lines["LK004"].append(SettlementLine(
        processor_reference=sale.processor_reference, type="sale",
        amount_cents=3000, card_last4=sale.card_last4))
    planted["amount_changed_later"] = t.transaction_id

    for i in range(4):
        add("RS002-R1", 500 + i, 999, last4="4444", sale_id="SPLIT-ODD")
    planted["odd_split_payment"] = "SPLIT-ODD"

    closed = day + timedelta(hours=18)  # 2:00 the next morning
    batches = [
        SettlementBatch(
            batch_id=f"B-{store}-{business_date:%Y%m%d}", processor="SimPay",
            store_id=store, business_date=business_date,
            closed_at=closed, lines=store_lines)
        for store, store_lines in lines.items()
    ]
    txns.sort(key=lambda x: x.occurred_at)
    return txns, batches, planted


if __name__ == "__main__":
    txns, batches, planted = generate()
    print(len(txns), "transactions,", len(batches), "settlement batches")
    for name, reference in planted.items():
        print(f"  {name}: {reference}")
