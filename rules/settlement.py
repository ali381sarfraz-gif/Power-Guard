def check_settlement(transactions, batches):
    """Compare POS card payments with the processor's settlement batches."""
    approved = [t for t in transactions if t.status == "approved"]
    voided = {t.original_transaction_id for t in approved if t.type == "void"}
    new_amounts = {t.original_transaction_id: t.amount_cents
                   for t in approved if t.type == "adjustment"}
    alerts = []

    for batch in batches:
        unmatched = {line.processor_reference: line for line in batch.lines}

        for t in approved:
            if (t.tender != "card" or t.type not in ("sale", "refund")
                    or t.store_id != batch.store_id
                    or t.occurred_at.date() != batch.business_date
                    or t.transaction_id in voided):
                continue

            line = unmatched.pop(t.processor_reference, None)
            expected = new_amounts.get(t.transaction_id, t.amount_cents)
            if line is None:
                alerts.append((batch.store_id, t.transaction_id,
                               "Approved on POS but not settled"))
            elif line.amount_cents != expected:
                alerts.append((batch.store_id, t.transaction_id,
                               "Settled amount differs from POS"))

        for reference in unmatched:
            alerts.append((batch.store_id, reference,
                           "Settled but not found in POS"))
    return alerts


if __name__ == "__main__":
    from adapters.simulator import generate

    transactions, batches, _ = generate()
    found = check_settlement(transactions, batches)
    print(len(found), "settlement alerts")
    for store, reference, reason in found:
        print(store, reference, reason)