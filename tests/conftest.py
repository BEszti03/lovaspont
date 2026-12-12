"""A tesztek a valódi PostgreSQL-t használják, nem mockot."""

import os

os.environ.setdefault(
    "DATABASE_URL",
    os.getenv(
        "TEST_DATABASE_URL",
        "postgresql+psycopg://lovaspont:lovaspont_dev_only@localhost:5432/lovaspont_test",
    ),
)
os.environ.setdefault("ENABLE_FAULT_INJECTION", "false")
os.environ.setdefault("FORCE_UNHEALTHY", "false")
os.environ.setdefault("LOG_LEVEL", "WARNING")
