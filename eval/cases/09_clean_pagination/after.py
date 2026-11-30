from dataclasses import dataclass
from math import ceil

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


@dataclass(frozen=True)
class Page:
    items: list
    page: int
    size: int
    total: int

    @property
    def pages(self) -> int:
        return ceil(self.total / self.size) if self.total else 0

    @property
    def has_next(self) -> bool:
        return self.page < self.pages


def clamp_page_size(size: int | None) -> int:
    if size is None:
        return DEFAULT_PAGE_SIZE
    return max(1, min(size, MAX_PAGE_SIZE))


def paginate(items: list, page: int = 1, size: int | None = None) -> Page:
    size = clamp_page_size(size)
    page = max(page, 1)
    start = (page - 1) * size
    return Page(items=items[start:start + size], page=page, size=size, total=len(items))
