from fastapi import APIRouter, HTTPException, Depends
from schemas.project import ProjectCreate, ArtResponse
from db.session import get_db
from sqlalchemy.orm import Session
from db.models import Arts

router = APIRouter()

@router.post("/projects",  status_code = 201, response_model = ArtResponse)
def post_result(project:ProjectCreate, 
                session:Session = Depends(get_db)):
    
    arts = Arts(title = project.title, size_x = project.width, 
                size_y = project.height)
    session.add(arts)
    session.commit()
    session.refresh(arts)
    
    return {"art_id": arts.art_id, "title": arts.title,
            "width": arts.size_x, "height": arts.size_y}
    