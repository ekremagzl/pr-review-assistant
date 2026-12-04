from cargo import db

FILTER_COLUMNS = {"company_id", "status", "from_city", "to_city", "courier_id"}


def find_shipments(filters):
    """Süzgeç sözlüğündeki alanlara göre gönderiler. Yalnızca FILTER_COLUMNS'taki alanlar kullanılır."""
    keys = [k for k in filters if k in FILTER_COLUMNS]
    where = " AND ".join(f"{k} = ?" for k in keys) or "1 = 1"
    return db.query(f"SELECT * FROM shipments WHERE {where} ORDER BY id", tuple(filters[k] for k in keys))


def get_shipment(shipment_id, company_id):
    rows = db.query("SELECT * FROM shipments WHERE id = ? AND company_id = ?", (shipment_id, company_id))
    return rows[0] if rows else None


def assign_courier(shipment_id, courier_id):
    db.execute("UPDATE shipments SET courier_id = ? WHERE id = ?", (courier_id, shipment_id))
