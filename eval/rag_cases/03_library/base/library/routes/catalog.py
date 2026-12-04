from library.catalog import get_book


class CatalogRoutes:
    prefix = "/catalog"

    def book(self, request, book_id):
        book = get_book(book_id)
        if book is None:
            return {"error": "kitap bulunamadı"}, 404
        return book
