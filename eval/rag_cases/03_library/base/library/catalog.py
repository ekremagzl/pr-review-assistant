from library import db


def get_book(book_id):
    rows = db.query("SELECT * FROM books WHERE id = ?", (book_id,))
    return rows[0] if rows else None


def books_by_author(author):
    return db.query("SELECT * FROM books WHERE author = ? ORDER BY title", (author,))


def search_books(text, limit=None):
    """Başlıkta ya da yazarda geçen kitaplar.

    limit verilmezse eşleşen BÜTÜN kayıtlar belleğe alınır (katalog 400 bin kitap). Ekranda birkaç sonuç
    gösterilecekse limit verin; sorgu o zaman LIMIT ile sınırlanır.
    """
    sql = "SELECT * FROM books WHERE title LIKE ? OR author LIKE ? ORDER BY title"
    params = (f"%{text}%", f"%{text}%")
    if limit is not None:
        sql += " LIMIT ?"
        params += (limit,)
    return db.query(sql, params)


def paginate(items, page, per_page=20):
    """Listenin bir sayfası. page 1'DEN başlar: ilk sayfa page=1."""
    start = (page - 1) * per_page
    return items[start:start + per_page]
