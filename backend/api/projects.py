from fastapi import APIRouter, HTTPException, Depends
from schemas.project import ProjectCreate
from db.session import get_db
from sqlalchemy.orm import Session

router = APIRouter()

@router.post("/projects",  status_code = 201)
def post_result(project:ProjectCreate, 
                session:Session = Depends(get_db)):
    return project
    