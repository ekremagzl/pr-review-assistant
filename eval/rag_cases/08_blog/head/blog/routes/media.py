import os

from blog import storage

IMPORT_DIR = "/srv/import/images"


class MediaRoutes:
    prefix = "/media"

    def upload_contract(self, request):
        """Yazarın imzalı sözleşmesi (kimlik bilgisi ve IBAN içerir)."""
        path = f"contracts/{request.user['id']}.pdf"
        url = storage.save(path, request.body)  # BUG(security, ctx)
        return {"url": url}

    def import_images(self, request):
        urls = []
        for name in sorted(os.listdir(IMPORT_DIR)):
            data = open(os.path.join(IMPORT_DIR, name), "rb").read()  # BUG(bug_risk|performance)
            urls.append(storage.save(f"images/{name}", data))
        return {"urls": urls}
