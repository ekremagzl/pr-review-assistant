import functools
import hmac


def form_endpoint(func):
    """Tarayıcıdan (oturum çereziyle) gelen değiştirici istekler için: CSRF belirtecini kontrol eder."""
    @functools.wraps(func)
    def wrapper(self, request, *args, **kwargs):
        sent = request.headers.get("X-CSRF-Token", "")
        if not hmac.compare_digest(sent, request.session.get("csrf", "")):
            return {"error": "CSRF"}, 403
        return func(self, request, *args, **kwargs)
    return wrapper


def api_endpoint(func):
    """CSRF kontrolünü KAPATIR. Yalnızca "Authorization: Bearer" belirteciyle çağrılan makine uç noktaları için.

    Oturum çerezi (request.session) kullanan tarayıcı isteklerinde KULLANMAYIN: başka bir site kullanıcının
    tarayıcısından istek gönderebilir.
    """
    @functools.wraps(func)
    def wrapper(self, request, *args, **kwargs):
        return func(self, request, *args, **kwargs)
    return wrapper


class Response(dict):
    def __init__(self, body=None, status=200):
        super().__init__(body or {})
        self.status, self.cookies = status, {}


def set_cookie(response, name, value, secure=False, httponly=False, samesite=None, max_age=None):
    """Cevaba çerez ekler. Varsayılanlar yerel geliştirme (http://localhost) içindir.

    Oturum ve kimlik çerezlerinde secure=True, httponly=True, samesite="Lax" VERİN; aksi halde çerez
    JavaScript'ten okunabilir ve şifresiz bağlantıda gönderilir.
    """
    response.cookies[name] = {"value": value, "secure": secure, "httponly": httponly, "samesite": samesite,
                              "max_age": max_age}
