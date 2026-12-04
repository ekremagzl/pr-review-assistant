from tickets.auth import check_login, new_session_token
from tickets.settings_store import load_settings, merge_settings, save_settings
from tickets.web import Response, form_endpoint, set_cookie

SESSIONS = {}


class AccountRoutes:
    prefix = "/account"

    def login(self, request):
        user_id = check_login(request.json["email"], request.json["password"])
        if user_id is None:
            return Response({"error": "e-posta ya da şifre hatalı"}, 401)
        token = new_session_token()
        SESSIONS[token] = user_id
        response = Response({"ok": True})
        set_cookie(response, "session", token, max_age=7 * 24 * 3600)  # BUG(security, ctx)
        return response

    @form_endpoint
    def update_settings(self, request):
        user_id = request.session["user_id"]
        settings = merge_settings(load_settings(user_id), request.json)  # BUG(bug_risk, ctx)
        save_settings(user_id, settings)
        return settings
