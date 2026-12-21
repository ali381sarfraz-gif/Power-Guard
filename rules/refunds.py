def check_refunds(transactions):
    """Return alerts for suspicious refunds. 'Please review', not proof."""
    approved = [t for t in transactions if t.status == "approved"]
    sales = {t.transaction_id: t for t in approved if t.type == "sale"}
    alerts = []

    for refund in approved:
        if refund.type != "refund":
            continue

        sale = sales.get(refund.original_transaction_id)
        card_sale = sale is not None and sale.tender == "card"

        if sale is None:
            reason = "Refund has no matching original sale"
        elif card_sale and refund.tender == "cash":
            reason = "Card sale was refunded in cash"
        elif (card_sale and refund.tender == "card"
              and sale.card_fingerprint != refund.card_fingerprint):
            reason = "Refund went to a different card than the sale"
        else:
            continue

        alerts.append((refund, reason))
    return alerts


if __name__ == "__main__":
    from adapters.simulator import generate

    transactions, _, _ = generate()
    found = check_refunds(transactions)
    print(len(found), "refund alerts")
    for refund, reason in found:
        print(refund.transaction_id, refund.register_id, reason)
        