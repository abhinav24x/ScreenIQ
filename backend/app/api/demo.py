from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.demo import run_larkfield_demo

router = APIRouter(prefix='/api/demos', tags=['Demonstration'])


@router.post('/larkfield', status_code=status.HTTP_201_CREATED)
def larkfield_demo(db: Session = Depends(get_db)):
    return run_larkfield_demo(db)
