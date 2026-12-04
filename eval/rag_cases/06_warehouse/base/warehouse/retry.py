import time


def with_retry(func, attempts=3, delay=0.5):
    """func'ı hata verdikçe yeniden çağırır (zaman aşımı, bağlantı hatası).

    YALNIZCA idempotent işlemler (okuma, aynı değeri yazma) için: istek karşı tarafta işlenmiş ama cevap
    gelmemiş olabilir, yeniden çağırmak işlemi bir kez daha yapar.
    """
    for attempt in range(attempts):
        try:
            return func()
        except (TimeoutError, ConnectionError):
            if attempt == attempts - 1:
                raise
            time.sleep(delay * (attempt + 1))
