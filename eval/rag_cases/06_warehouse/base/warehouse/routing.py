def pick_route(lines):
    """Toplama sırası: koridor ve rafa göre en kısa yol.

    Verilen listeyi YERİNDE sıralar (kopya oluşturmaz, büyük siparişlerde bellek için) ve aynı listeyi döndürür.
    """
    lines.sort(key=lambda line: (line["aisle"], line["shelf"]))
    return lines
