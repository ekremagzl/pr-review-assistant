from datetime import datetime

from clinic import settings


def validate_slot(starts_at, minutes):
    """Randevu saatini kontrol eder ve HATA MESAJLARININ LİSTESİNİ döndürür. Boş liste: saat geçerli.

    Örnek: validate_slot(...) -> ["mesai saati dışında"]
    """
    errors = []
    if starts_at < datetime.now():
        errors.append("geçmiş bir saat")
    end_hour = starts_at.hour + (starts_at.minute + minutes) / 60
    if starts_at.hour < settings.OPENING_HOUR or end_hour > settings.CLOSING_HOUR:
        errors.append("mesai saati dışında")
    if starts_at.weekday() == 6:
        errors.append("pazar günü kapalı")
    return errors


def compare_slots(a, b):
    """Sıralama için karşılaştırma: a, b'den önceyse -1, aynıysa 0, sonraysa 1 (functools.cmp_to_key ile kullanılır)."""
    return (a > b) - (a < b)
