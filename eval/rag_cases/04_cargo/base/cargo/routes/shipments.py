from cargo.shipments import get_shipment


class ShipmentRoutes:
    prefix = "/shipments"

    def show(self, request, shipment_id):
        shipment = get_shipment(shipment_id, request.user["company_id"])
        if shipment is None:
            return {"error": "gönderi bulunamadı"}, 404
        return shipment
