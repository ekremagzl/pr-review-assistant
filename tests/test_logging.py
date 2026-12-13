"""İndirme adresindeki token loglara düşmesin: httpx'in INFO istek logları kapalı olmalı."""

import logging

import app.main  # noqa: F401  (log ayarı modül yüklenirken yapılır)


def test_httpx_info_logs_are_off():
    assert not logging.getLogger("httpx").isEnabledFor(logging.INFO)
    assert logging.getLogger("httpx").isEnabledFor(logging.WARNING)
