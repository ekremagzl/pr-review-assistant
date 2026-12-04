from warehouse import db


class OutOfStock(Exception):
    """İstenen miktar rafta yok. ValueError'dan TÜREMEZ."""

    def __init__(self, sku, wanted, available):
        super().__init__(f"{sku}: {wanted} istendi, {available} var")
        self.sku, self.wanted, self.available = sku, wanted, available


def available(sku):
    return db.query("SELECT COALESCE(SUM(qty), 0) AS n FROM bins WHERE sku = ?", (sku,))[0]["n"]


def reserve(order_id, sku, qty):
    """Sipariş için stok ayırır. Yeterli stok yoksa OutOfStock fırlatır."""
    have = available(sku)
    if have < qty:
        raise OutOfStock(sku, qty, have)
    db.execute("INSERT INTO reservations (order_id, sku, qty) VALUES (?, ?, ?)", (order_id, sku, qty))


def get_bin(bin_id):
    """Rafın bilgisi. Dönen sözlük bir KOPYADIR: değiştirmek veritabanını değiştirmez, update_bin kullanın."""
    rows = db.query("SELECT * FROM bins WHERE id = ?", (bin_id,))
    return dict(rows[0]) if rows else None


def update_bin(bin_id, qty):
    db.execute("UPDATE bins SET qty = ? WHERE id = ?", (qty, bin_id))
