import os

DEFAULTS = {"SMS_ENABLED": "false", "DELAY_HOURS": "48", "CARRIER_URL": "https://api.carrier.example.com/v2"}


def get(name, default=None):
    """Ayarın HAM değeri. Değerler ortam değişkeninden geldiği için hep METİNDİR ("true", "false", "48").

    Açık/kapalı ayarlar için get_bool, sayılar için get_int kullanın.
    """
    return os.environ.get(name, DEFAULTS.get(name, default))


def get_bool(name):
    return str(get(name, "false")).strip().lower() in ("1", "true", "yes", "on")


def get_int(name):
    return int(get(name, "0"))
