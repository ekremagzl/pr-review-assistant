import copy
import json

from tickets import db

DEFAULT_SETTINGS = {
    "email": {"receipts": True, "reminders": True, "newsletter": False},
    "sms": {"reminders": False},
    "language": "tr",
}


def load_settings(user_id):
    rows = db.query("SELECT settings FROM users WHERE id = ?", (user_id,))
    saved = json.loads(rows[0]["settings"]) if rows and rows[0]["settings"] else {}
    return deep_merge(DEFAULT_SETTINGS, saved)


def save_settings(user_id, settings):
    db.execute("UPDATE users SET settings = ? WHERE id = ?", (json.dumps(settings), user_id))


def merge_settings(base, override):
    """SIĞ birleştirme: override'daki her anahtar base'dekini TAMAMEN değiştirir; iç içe sözlükler birleştirilmez.

    Ör. merge_settings({"email": {"a": 1, "b": 2}}, {"email": {"a": 0}}) -> {"email": {"a": 0}}.
    İç içe ayarlarda deep_merge kullanın.
    """
    return {**base, **override}


def deep_merge(base, override):
    result = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result
