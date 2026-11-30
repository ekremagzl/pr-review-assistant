import logging

import requests

logger = logging.getLogger(__name__)

PAYMENT_API = "https://api.payments.example.com/v1"
REFUND_WINDOW_DAYS = 14


def refund_order(order, reason):
    logger.info("Refund requested: order=%s card=%s", order["id"], order["card_number"])  # BUG(security, ood)
    response = requests.post(  # BUG(bug_risk|performance, ood)
        f"{PAYMENT_API}/refunds",
        json={"order_id": order["id"], "amount": str(order["total"]), "reason": reason},
    )
    if response.status_code != 200:
        logger.error("Refund failed for order %s: %s", order["id"], response.text)
    return response.json()["refund_id"]  # BUG(bug_risk, ood)


def split_payment(total, parts):
    if parts < 1:
        raise ValueError("parts must be at least 1")
    share = round(total / parts, 2)  # BUG(bug_risk, ood)
    return [share] * parts


def refundable_amount(order, refunds):
    already = sum(r["amount"] for r in refunds if r["status"] == "succeeded")
    return max(order["total"] - already, 0)
