# Yetki seviyeleri: KÜÇÜK sayı DAHA YÜKSEK yetki demektir (owner en güçlü, viewer en zayıf).
ROLE_LEVEL = {"owner": 0, "admin": 1, "staff": 2, "viewer": 3}


def level(role):
    return ROLE_LEVEL[role]


def at_least(role, needed):
    """role, needed kadar ya da daha yetkili mi? Ör. at_least("admin", "staff") -> True."""
    return level(role) <= level(needed)
