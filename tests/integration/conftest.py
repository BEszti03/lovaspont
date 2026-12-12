import os
import subprocess
import sys
import time

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.db import engine
from app.seed import seed as seed_reference_data


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    deadline = time.time() + 60
    last_error: Exception | None = None
    while time.time() < deadline:
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            break
        except OperationalError as exc:  # pragma: no cover - csak lassú indulásnál
            last_error = exc
            time.sleep(1)
    else:  # pragma: no cover
        raise RuntimeError("A tesztadatbázis nem indult el 60 másodpercen belül.") from last_error

    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        check=True,
        env={**os.environ, "DATABASE_URL": os.environ["DATABASE_URL"]},
        capture_output=True,
        text=True,
    )


@pytest.fixture(autouse=True)
def clean_database(migrated_database) -> None:
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE bookings, horses, instructors RESTART IDENTITY CASCADE"))
    seed_reference_data()


@pytest.fixture
def client(clean_database):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
