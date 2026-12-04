from library.catalog import books_by_author, get_book, paginate, search_books

MAX_RESULTS = 200


class CatalogRoutes:
    prefix = "/catalog"

    def book(self, request, book_id):
        book = get_book(book_id)
        if book is None:
            return {"error": "kitap bulunamadı"}, 404
        return book

    def suggest(self, request):
        text = request.args.get("q", "").strip()
        if len(text) < 2:
            return []
        books = search_books(text)[:5]  # BUG(performance, ctx)
        return [{"id": b["id"], "title": b["title"]} for b in books]

    def search(self, request):
        text = request.args.get("q", "").strip()
        page = int(request.args.get("page", 0))
        results = search_books(text, limit=MAX_RESULTS)
        return {"total": len(results), "items": paginate(results, page)}  # BUG(bug_risk, ctx)

    def author(self, request):
        name = request.args.get("name", "").strip()
        list = books_by_author(name)  # BUG(readability)
        return [{"id": b["id"], "title": b["title"]} for b in list]
