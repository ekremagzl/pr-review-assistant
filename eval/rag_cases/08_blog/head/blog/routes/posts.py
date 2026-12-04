import json

from blog.i18n import set_language, translate
from blog.posts import _fetch_post_row, all_posts, get_post, insert_post, list_posts
from blog.text import excerpt

PAGE_SIZE = 20


class PostRoutes:
    prefix = "/posts"

    def show(self, request, post_id):
        post = get_post(post_id)
        if post is None or post["status"] != "published":
            return {"error": "yazı bulunamadı"}, 404
        return post

    def index(self, request):
        page = max(int(request.args.get("page", 1)), 1)
        items = list_posts(PAGE_SIZE, (page - 1) * PAGE_SIZE)
        return {"total": len(all_posts()), "page": page, "items": items}  # BUG(performance, ctx)

    def create(self, request):
        title = request.json["title"].strip()
        slug = "-".join(title.lower().split())  # BUG(readability|bug_risk, ctx)
        post_id = insert_post(request.user["id"], title, slug, request.json["body"])
        return {"id": post_id, "slug": slug}

    def share_card(self, request, post_id):
        row = _fetch_post_row(post_id)  # BUG(readability, ctx)
        if row is None or row["status"] != "published":
            return {"error": "yazı bulunamadı"}, 404
        return {"title": row["title"], "summary": excerpt(row["body"], 25)}

    def preview(self, request, post_id):
        post = get_post(post_id)
        if post is None or post["author_id"] != request.user["id"]:
            return {"error": "yazı bulunamadı"}, 404
        set_language(request.args.get("lang", "tr"))  # BUG(bug_risk, ctx)
        return {"label": translate("draft"), "title": post["title"], "body": post["body"]}

    def import_feed(self, request):
        imported = 0
        try:
            for item in json.loads(request.body)["items"]:
                insert_post(request.user["id"], item["title"], item["slug"], item["body"])
                imported += 1
        finally:
            return {"imported": imported}  # BUG(bug_risk)
