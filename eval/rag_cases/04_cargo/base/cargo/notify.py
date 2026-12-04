from cargo import db


def notify(courier_ids, message):
    """Kuryelerin uygulamasına bildirim. courier_ids: kurye kimliklerinin LİSTESİ (ör. ["K17", "K22"]).

    Listedeki her kimlik için ayrı bir bildirim kaydı açılır.
    """
    for courier_id in courier_ids:
        db.execute("INSERT INTO notifications (courier_id, message) VALUES (?, ?)", (courier_id, message))
