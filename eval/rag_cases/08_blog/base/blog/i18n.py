MESSAGES = {
    "tr": {"read_more": "Devamını oku", "draft": "Taslak"},
    "en": {"read_more": "Read more", "draft": "Draft"},
}
_state = {"language": "tr"}


def set_language(language):
    """Dili SÜREÇ GENELİNDE değiştirir: bu süreçteki BÜTÜN istekler etkilenir. Yalnızca açılışta çağrılır.

    Tek bir istek için translate(key, language=...) kullanın.
    """
    _state["language"] = language


def translate(key, language=None):
    return MESSAGES[language or _state["language"]][key]
