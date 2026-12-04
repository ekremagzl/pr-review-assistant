from blog.posts import get_post


class PostRoutes:
    prefix = "/posts"

    def show(self, request, post_id):
        post = get_post(post_id)
        if post is None or post["status"] != "published":
            return {"error": "yazı bulunamadı"}, 404
        return post
