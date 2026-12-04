import functools
import json
from pathlib import Path

RULES_FILE = Path(__file__).with_name("packing_rules.json")


def load_rules():
    """Paketleme kurallarını diskten OKUYUP ayrıştırır (dosya 2 MB, her çağrı ~40 ms).

    Uygulama içinde rules() kullanın; o, sonucu süreç boyunca önbellekte tutar.
    """
    return json.loads(RULES_FILE.read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=1)
def rules():
    return load_rules()


def box_for(rules_data, sku, qty):
    for rule in rules_data["boxes"]:
        if sku.startswith(rule["prefix"]) and qty <= rule["max_qty"]:
            return rule["box"]
    return rules_data["default_box"]
