from decimal import Decimal

PRICES = {"muayene": Decimal("850.00"), "kontrol": Decimal("400.00"), "tahlil": Decimal("1250.50")}


def price_of(service):
    """Hizmetin KDV dahil fiyatı, Decimal olarak. Kuruş hatası olmasın diye float kullanılmaz;
    çarpan ve eklemeleri de Decimal verin (ör. Decimal("1.03"))."""
    return PRICES[service]
