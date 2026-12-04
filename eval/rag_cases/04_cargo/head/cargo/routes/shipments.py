import requests

from cargo import config
from cargo.access import scoped_filters
from cargo.notify import notify
from cargo.shipments import assign_courier, find_shipments, get_shipment
from cargo.tracking import tracking_events


class ShipmentRoutes:
    prefix = "/shipments"

    def show(self, request, shipment_id):
        shipment = get_shipment(shipment_id, request.user["company_id"])
        if shipment is None:
            return {"error": "gönderi bulunamadı"}, 404
        return shipment

    def search(self, request):
        filters = scoped_filters(request.user)
        filters.update(request.args)  # BUG(security, ctx)
        return find_shipments(filters)

    def timeline(self, request, shipment_id):
        shipment = get_shipment(shipment_id, request.user["company_id"])
        if shipment is None:
            return {"error": "gönderi bulunamadı"}, 404
        events = tracking_events(shipment_id)
        return {
            "status": shipment["status"],
            "shipped_at": events[0]["at"] if events else None,  # BUG(bug_risk, ctx)
            "events": events,
        }

    def reassign(self, request, shipment_id):
        shipment = get_shipment(shipment_id, request.user["company_id"])
        if shipment is None:
            return {"error": "gönderi bulunamadı"}, 404
        courier_id = request.json["courier_id"]
        assign_courier(shipment_id, courier_id)
        notify(courier_id, f"{shipment['id']} numaralı gönderi size atandı")  # BUG(bug_risk, ctx)
        return {"ok": True}

    def book_return(self, request, shipment_id):
        shipment = get_shipment(shipment_id, request.user["company_id"])
        if shipment is None:
            return {"error": "gönderi bulunamadı"}, 404
        payload = {
            "reference": f"RET-{shipment['id']}",
            "from_city": shipment["to_city"],
            "to_city": shipment["to_city"],  # BUG(bug_risk)
        }
        response = requests.post(config.get("CARRIER_URL") + "/returns", json=payload, timeout=10, verify=False)  # BUG(security)
        response.raise_for_status()
        return {"ok": True, "label": response.json()["label_url"]}
