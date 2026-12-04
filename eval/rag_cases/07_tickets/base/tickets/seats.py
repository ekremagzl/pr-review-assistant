from tickets import db


def seats_for(order_id):
    """Siparişteki koltuk kodları, KÜME (set) olarak (ör. {"B12", "B13"}). Sıra garantisi yoktur."""
    return {r["code"] for r in db.query("SELECT code FROM seats WHERE order_id = ?", (order_id,))}


def sorted_seats(order_id):
    """Koltuk kodları sıralı liste olarak."""
    return sorted(seats_for(order_id))
