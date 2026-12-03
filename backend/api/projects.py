from fastapi import APIRouter, HTTPException
from schemas.project import ProjectCreate

router = APIRouter()

@router.post("/projects",  status_code = 201)
def post_result(project:ProjectCreate):
    return project
    