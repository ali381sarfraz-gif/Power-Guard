"""Staff cash risk. A score means "please review", not proof of theft."""
from statistics import median

# Simulated data for five shifts. Shortages are in cents, one per shift.
STAFF = [
    # store, register, staff, shortages, voids, no-sales, unmatched refunds
    ("RS002", "RS002-R2", "C-201", [0, 4000, 0, 3500, 4000], 6, 4, 1),
    ("DT001", "DT001-R1", "C-101", [0, 0, 800, 0, 0], 1, 1, 0),
    ("HW003", "HW003-R1", "C-301", [0, 0, 0, 0, 0], 2, 0, 0),
    ("LK004", "LK004-R1", "C-401", [0, 0, 0, 0, 0], 1, 1, 0),
]


def cash_risk(staff=STAFF):
    usual_voids = median(s[4] for s in staff)
    usual_opens = median(s[5] for s in staff)
    results = []
    for store, register, who, shortages, voids, opens, refunds in staff:
        score, reasons = 0, []
        short_shifts = sum(1 for cents in shortages if cents > 500)
        if short_shifts:
            score += min(short_shifts * 15, 45)
            reasons.append(f"Drawer short on {short_shifts} of {len(shortages)} shifts")
        if voids - usual_voids >= 1:
            score += min(int(voids - usual_voids) * 5, 25)
            reasons.append(f"{voids} cash voids, usual is {usual_voids:g}")
        if opens - usual_opens >= 1:
            score += min(int(opens - usual_opens) * 4, 20)
            reasons.append(f"{opens} no-sale drawer opens, usual is {usual_opens:g}")
        if refunds:
            score += min(refunds * 10, 20)
            reasons.append(f"Cash refunds with no original sale: {refunds}")
        results.append({
            "store": store, "register": register, "staff": who,
            "short_cents": sum(shortages), "score": min(score, 100),
            "level": "Review" if score >= 60 else "Watch" if score >= 30 else "Normal",
            "reasons": reasons,
        })
    return sorted(results, key=lambda r: r["score"], reverse=True)
