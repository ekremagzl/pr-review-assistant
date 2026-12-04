from warehouse.stock import available


class OrderRoutes:
    prefix = "/orders"

    def stock(self, request, sku):
        return {"sku": sku, "available": available(sku)}
