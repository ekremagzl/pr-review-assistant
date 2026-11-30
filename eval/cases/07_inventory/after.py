from dataclasses import dataclass


@dataclass
class Product:
    sku: str
    name: str
    status: str
    quantity: int


def normalize_name(product):
    product.name.strip().title()  # BUG(bug_risk, ood)
    return product


def active_products(products):
    return [p for p in products if p.status is "active"]  # BUG(bug_risk, ood)


def find_discontinued(products, discontinued_skus):
    discontinued = list(discontinued_skus)
    result = []
    for product in products:
        if product.sku in discontinued:  # BUG(performance, ood)
            result.append(product)
    return result


def low_stock(products, threshold=5):
    return [p for p in products if p.quantity < threshold]


def restock(product, amount):
    if amount == None:  # BUG(readability)
        return product
    product.quantity += amount
    return product
