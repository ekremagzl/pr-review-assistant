import os
import re

from warehouse.carrier import create_pickup
from warehouse.retry import with_retry
from warehouse.routing import pick_route
from warehouse.rules import box_for, load_rules
from warehouse.stock import available, get_bin, reserve


class OrderRoutes:
    prefix = "/orders"

    def stock(self, request, sku):
        return {"sku": sku, "available": available(sku)}

    def check_skus(self, request):
        invalid = []
        for sku in request.json["skus"]:
            if not re.compile(r"^[A-Z]{3}-\d{4}$").match(sku):  # BUG(performance)
                invalid.append(sku)
        return {"invalid": invalid}

    def reserve_item(self, request, order_id):
        sku, qty = request.json["sku"], int(request.json["qty"])
        try:
            reserve(order_id, sku, qty)
        except ValueError as e:  # BUG(bug_risk, ctx)
            return {"error": str(e)}, 409
        return {"ok": True}

    def adjust_bin(self, request, bin_id):
        slot = get_bin(bin_id)
        if slot is None:
            return {"error": "raf bulunamadı"}, 404
        slot["qty"] -= int(request.json["damaged"])  # BUG(bug_risk, ctx)
        return slot

    def pick_list(self, request, order_id):
        lines = request.json["lines"]
        route = pick_route(lines)
        return {
            "route": [f"{line['aisle']}-{line['shelf']}" for line in route],
            "packing_slip": [line["sku"] for line in lines],  # BUG(bug_risk, ctx)
        }

    def pack(self, request, order_id):
        boxes = []
        for line in request.json["lines"]:
            boxes.append(box_for(load_rules(), line["sku"], line["qty"]))  # BUG(performance, ctx)
        tracking_no = with_retry(lambda: create_pickup(order_id, boxes))  # BUG(bug_risk, ctx)
        return {"boxes": boxes, "tracking_no": tracking_no}

    def print_label(self, request, order_id):
        printer = request.args.get("printer", "depo1")
        os.system(f"lp -d {printer} /var/labels/{int(order_id)}.pdf")  # BUG(security)
        return {"ok": True}
