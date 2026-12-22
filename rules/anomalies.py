from datetime import timedelta


def check_anomalies(transactions):
    """Duplicate charges, late voids, changed amounts and odd split payments."""
    approved = sorted((t for t in transactions if t.status == "approved"),
                      key=lambda t: t.occurred_at)
    sales = {t.transaction_id: t for t in approved if t.type == "sale"}
    card_sales = [t for t in sales.values() if t.tender == "card"]
    alerts = []

    last_charge = {}
    splits = {}
    for t in card_sales:
        key = (t.store_id, t.register_id, t.card_fingerprint, t.amount_cents)
        before = last_charge.get(key)
        if (before and before.sale_id != t.sale_id
                and t.occurred_at - before.occurred_at <= timedelta(minutes=2)):
            alerts.append((t.store_id, t.transaction_id,
                           "Possible duplicate card charge"))
        last_charge[key] = t
        splits.setdefault((t.store_id, t.sale_id, t.card_fingerprint), []).append(t)

    for t in approved:
        sale = sales.get(t.original_transaction_id)
        if sale is None:
            continue
        if t.type == "void" and t.occurred_at - sale.occurred_at > timedelta(minutes=15):
            alerts.append((t.store_id, t.transaction_id,
                           "Sale voided long after payment"))
        if t.type == "adjustment" and t.amount_cents - t.tip_cents != sale.amount_cents:
            alerts.append((t.store_id, t.transaction_id,
                           "Amount changed after the sale"))

    for (store, sale_id, _), charges in splits.items():
        if len(charges) >= 3:
            alerts.append((store, sale_id,
                           "One card charged 3 or more times in one sale"))
    return alerts
