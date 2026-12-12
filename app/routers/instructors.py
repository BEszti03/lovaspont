from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Instructor
from app.schemas import InstructorOut

router = APIRouter(tags=["instructors"])


@router.get("/instructors", response_model=list[InstructorOut])
def list_instructors(db: Session = Depends(get_db)) -> list[InstructorOut]:
    rows = db.execute(select(Instructor).order_by(Instructor.name)).scalars().all()
    return [InstructorOut.model_validate(row) for row in rows]
