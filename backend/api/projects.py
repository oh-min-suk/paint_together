from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from schemas.project import ProjectCreate, ArtResponse, ArtResponses, ArtPatch, ArtGet, InviteResponse, InviteRequest
from sqlalchemy.orm import Session
from sqlalchemy import select
import base64
import jwt

from db.session import get_db
from db.models import Arts, ArtContent, Participants, ParticipantsArt
from api.upload import check_file
from image.convert import convert_to_pixel
from image.exception import ImageAreaError
from db.color_util import get_base_color
from api.auth import get_current_user, make_token, INVITE_TTL, ALG
from config.settings import JWT_SECRET_KEY

#Arts와 연결된 API router
router = APIRouter()

#새 작품 메타데이터 생성
@router.post("/projects",  status_code = 201, response_model = ArtResponse)
def init_grid(file:UploadFile = File(),
            project:ProjectCreate = Form(), 
            session:Session = Depends(get_db),
            user:Participants = Depends(get_current_user)):
    #도안 생성 위한 자료 생성
    area = (project.left, project.upper, project.right, project.lower)
    img = check_file(file)
    base_color = get_base_color(session)
    
    #기본 도안 생성
    try:
        grid = convert_to_pixel(img, base_color, area,
                                project.window_level, project.edge_level)
    except ImageAreaError:
        raise HTTPException(status_code = 422, detail = "invalid area")
    
    #ARTS DB에 저장할 객체 생성 후 저장
    height, width = grid.shape
    arts = Arts(title = project.title, width = width, height = height)
    
    session.add(arts)
    session.flush()
    
    #ARTCONTENT DB에 저장할 객체 생성 후 저장
    pk = arts.art_id
    paint = bytes(height*width)
    base = grid.tobytes()
    content = ArtContent(art_id = pk, answer = base, painted = paint)
    session.add(content)
    
    #ParticipantsArt에 저장할 객체 생성 후 저장
    user_art = ParticipantsArt(art_id = pk, user_id = user.user_id)
    session.add(user_art)
    
    #최종 commit
    session.commit()
    
    return {"art_id": arts.art_id, "title": arts.title,
            "width": arts.width, "height": arts.height,
            "complete": arts.complete, "last_edit": arts.last_edit}

@router.get("/projects/{art_id}/content", response_model = ArtGet)
def get_art_content(art_id:int, session:Session = Depends(get_db)):
    #width, height, palette(전체 색) 추출
    metadata = session.get(Arts, art_id)
    
    if metadata is None:
        raise HTTPException(status_code = 404, detail = f"art_id = {art_id} doesn't exist")
    
    width, height = metadata.width, metadata.height
    palette = get_base_color(session)
    
    #answer, painted 문자열 변환
    content = session.get(ArtContent, art_id)
    answer = base64.b64encode(content.answer).decode('utf-8')
    painted = base64.b64encode(content.painted).decode('utf-8')
    
    return {"art_id":art_id, "width":width, "height":height,
            "palette": palette, "answer":answer, "painted":painted}
    

@router.post("/projects/{art_id}/invite", response_model = InviteResponse)
def invite_user(art_id:int, 
                    session:Session = Depends(get_db),
                    user:Participants = Depends(get_current_user)):
    #작품 존재여부 확인
    art = session.get(Arts,art_id)
    if art is None:
        raise HTTPException(status_code = 404, detail = f"art_id = {art_id} doesn't exist")
    
    #사용자 권한 여부 확인
    authority = session.get(ParticipantsArt, (user.user_id, art_id))
    if authority is None:
        raise HTTPException(status_code = 403, detail = f"{user.user_id} doesn't have authority")
    
    #초대 토큰 생성
    token = make_token(art_id, INVITE_TTL, "invite")
    
    return {"invite_token": token}

@router.post("/projects/join", response_model = ArtResponse)
def join_user(token:InviteRequest,
              user:Participants = Depends(get_current_user), 
              session:Session = Depends(get_db)):
    token_str = token.invite_token
    #토큰 위조, 만료 여부 확인
    try:
        decoded = jwt.decode(token_str, JWT_SECRET_KEY, algorithms = [ALG])
    except jwt.InvalidTokenError:
        raise HTTPException(status_code = 400, detail = "invalid token")
    
    #invite 토큰인지 확인
    try:
        if decoded["type"] == "invite":
            art = session.get(Arts, decoded["art_id"])
        else:
            raise HTTPException(status_code = 400, detail = "invalid token")
    except KeyError:
        raise HTTPException(status_code = 400, detail = "invalid token")
    
    #art_id 유효한지 확인
    if art is None:
        raise HTTPException(status_code = 404, detail = f"{decoded["art_id"]} doesn't exist")
    
    #이미 ParticipantsArt에 존재하는지 확인
    link = session.get(ParticipantsArt, (user.user_id, decoded["art_id"]))
    if link is None:
        new_link = ParticipantsArt(user_id = user.user_id, art_id = decoded["art_id"])
        session.add(new_link)
        session.commit()
    
    #반환할 그림 정보 생성
    result = get_metadata(art_id = decoded["art_id"], session = session)
    return result

@router.get("/projects", status_code = 200, response_model = ArtResponses)
def get_projects(user:Participants = Depends(get_current_user), session:Session = Depends(get_db)):
    #user가 진행 중인 art 목록 불러오기
    stmt = select(Arts).join(ParticipantsArt, ParticipantsArt.art_id == Arts.art_id).where(ParticipantsArt.user_id == user.user_id).order_by(Arts.art_id.desc())
    result = session.execute(stmt).scalars().all()
    
    tmp = []
    for art in result:
        res = {"art_id": art.art_id, "title": art.title,
        "width": art.width, "height": art.height,
        "complete" : art.complete, "last_edit": art.last_edit}
        tmp.append(res)
        
    return {"projects":tmp}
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
    