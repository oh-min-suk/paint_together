from fastapi import APIRouter, HTTPException, Depends
from schemas.project import ProjectCreate, ArtResponse, ArtPatch
from db.session import get_db
from sqlalchemy.orm import Session
from db.models import Arts

#Arts와 연결된 API router
router = APIRouter()

#새 작품 메타데이터 생성
@router.post("/projects",  status_code = 201, response_model = ArtResponse)
def post_result(project:ProjectCreate, 
                session:Session = Depends(get_db)):
    
    arts = Arts(title = project.title, width = project.width, 
                height = project.height)
    session.add(arts)
    session.commit()
    session.refresh(arts)
    
    return {"art_id": arts.art_id, "title": arts.title,
            "width": arts.width, "height": arts.height,
            "complete": arts.complete, "last_edit": arts.last_edit}

@router.get("/projects/{art_id}", response_model = ArtResponse)
def get_metadata(art_id: int,session:Session = Depends(get_db)):
    metadata = session.get(Arts, art_id)
    #조회 실패
    if(metadata is None):
        raise HTTPException(status_code = 404, detail = f"art_id = {art_id} doesn't exist")
    #조회 성공
    return {"art_id": metadata.art_id, "title": metadata.title,
        "width": metadata.width, "height": metadata.height,
        "complete" : metadata.complete, "last_edit": metadata.last_edit}

@router.patch("/projects/{art_id}", response_model = ArtResponse)
def update_metadata(art_id: int, change: ArtPatch, session:Session = Depends(get_db)):
    metadata = session.get(Arts, art_id)
    #조회 실패
    if(metadata is None):
        raise HTTPException(status_code = 404, detail = f"art_id = {art_id} doesn't exist")
    #조회 성공
    #수정 사항 추출
    request = change.model_dump(exclude_unset=True)
    for feature, value in request.items():
        setattr(metadata, feature, value)

    session.commit()
    session.refresh(metadata)
    
    return {"art_id": metadata.art_id, "title": metadata.title,
        "width": metadata.width, "height": metadata.height,
        "complete" : metadata.complete, "last_edit": metadata.last_edit}

@router.delete("/projects/{art_id}", status_code = 204)
def delete_art(art_id:int, session:Session = Depends(get_db)):
    target = session.get(Arts, art_id)
    #조회 실패
    if target is None:
        raise HTTPException(status_code = 404, detail = f"art_id = {art_id} doesn't exist")
    #조회 성공 시 삭제
    session.delete(target)
    session.commit()
    