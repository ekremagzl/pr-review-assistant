import os

import yaml

DEFAULTS = {
    "db_host": "localhost",
    "db_user": "app",
    "db_password": "Sup3rS3cret!2024",  # BUG(security)
    "pool_size": 10,
}


def load_settings(path):
    with open(path) as f:
        data = yaml.unsafe_load(f)  # BUG(security)
    settings = {**DEFAULTS, **(data or {})}
    assert settings["pool_size"] > 0, "pool_size must be positive"  # BUG(bug_risk|security, ood)
    return settings


def read_secret_file(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except Exception:  # BUG(bug_risk)
        pass


def database_url(settings):
    host = os.getenv("DB_HOST", settings["db_host"])
    return f"postgresql://{settings['db_user']}@{host}/app"
