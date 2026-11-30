from collections import defaultdict

from app.db import get_connection


def monthly_sales(year, month, region):
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, customer_id, total FROM orders WHERE year = %s AND month = %s AND region = '%s'"
            % (year, month, region)  # BUG(security)
        )
        orders = cur.fetchall()
        names = {}
        for order_id, customer_id, total in orders:
            cur.execute("SELECT name FROM customers WHERE id = %s", (customer_id,))  # BUG(performance)
            row = cur.fetchone()
            names[order_id] = row[0] if row else "?"
    return orders, names


def completion_rate(done, total):
    if total == 0:
        return 0
    return done // total * 100  # BUG(bug_risk, ood)


def to_csv(orders):
    csv = "order_id,customer_id,total\n"
    for order_id, customer_id, total in orders:
        csv += f"{order_id},{customer_id},{total:.2f}\n"  # BUG(performance)
    return csv


def totals_by_customer(orders):
    totals = defaultdict(float)
    for _, customer_id, total in orders:
        totals[customer_id] += total
    return dict(totals)
