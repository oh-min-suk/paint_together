from fastapi import APIRouter, HTTPException, Depends
from schemas.project import ProjectCreate, ArtResponse
from db.session import get_db
from sqlalchemy.orm import Session
from db.models import Arts

router = APIRouter()

#새 작품 메타데이터 생성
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

@router.get("/projects/{art_id}")
def get_metadata(art_id: int,session:Session = Depends(get_db)):
    metadata = session.get(Arts, art_id)
    #조회 실패
    if(metadata is None):
        raise HTTPException(status_code = 404, detail = f"art_id = {art_id} 인 작품이 없습니다.")
    #조회 성공
    return {"art_id": metadata.art_id, "title": metadata.title,
        "size_x": metadata.size_x, "size_y": metadata.size_y,
        "complete" : metadata.complete}
        