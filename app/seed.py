"""Idempotens törzsadat-feltöltés."""

import logging

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Horse, Instructor

logger = logging.getLogger(__name__)

HORSES = ("Bolygó", "Csillag", "Villám")
INSTRUCTORS = ("Kovács Anna", "Nagy Péter", "Szabó Judit")


def seed() -> None:
    with SessionLocal() as session:
        existing_horses = set(session.execute(select(Horse.name)).scalars().all())
        for name in HORSES:
            if name not in existing_horses:
                session.add(Horse(name=name))

        existing_instructors = set(session.execute(select(Instructor.name)).scalars().all())
        for name in INSTRUCTORS:
            if name not in existing_instructors:
                session.add(Instructor(name=name))

        session.commit()
    logger.info("seed data ensured", extra={"event": "seed"})


if __name__ == "__main__":
    seed()
