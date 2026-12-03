import threading
from collections import defaultdict
from contextlib import contextmanager

_locks = defaultdict(threading.Lock)


@contextmanager
def room_lock(room_id):
    """Müsaitlik kontrolü ile kaydın yazılması arasına başka istek girmesin diye tutulur."""
    with _locks[room_id]:
        yield
