from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form, Response
from schemas.project import ProjectCreate, ArtResponse, ArtResponses, ArtPatch, ArtGet, InviteResponse, InviteRequest
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session
from typing import Literal
from sqlalchemy import select
from redis import RedisError
import base64
import jwt

from db.session import get_db
from db.models import Arts, ArtContent, Participants, ParticipantsArt
from api.upload import check_file
from image.convert import convert_to_pixel
from image.exception import ImageAreaError
from db.color_util import get_base_color
from api.auth import get_current_user, make_invite_token, get_participant_art, ALG
from config.settings import JWT_SECRET_KEY
from api.ws import manager, get_key
from image.render import SCREEN_SIZES, make_result
from db.redis_client import redis_client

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
def get_art_content(session:Session = Depends(get_db),
                    art:Arts = Depends(get_participant_art)):
    #width, height, palette(전체 색) 추출
    width, height = art.width, art.height
    palette = get_base_color(session)
    
    #answer, painted 문자열 변환
    content = session.get(ArtContent, art.art_id)
    answer = base64.b64encode(content.answer).decode('utf-8')
    painted = base64.b64encode(content.painted).decode('utf-8')
    
    return {"art_id":art.art_id, "width":width, "height":height,
            "palette": palette, "answer":answer, "painted":painted}
    

@router.post("/projects/{art_id}/invite", response_model = InviteResponse)
def invite_user(session:Session = Depends(get_db),
                art:Arts = Depends(get_participant_art)):
    #초대 토큰 생성
    token = make_invite_token(art.art_id)
    
    return {"invite_token": token}

@router.post("/projects/join", response_model = ArtResponse)
def join_user(token:InviteRequest,
              user:Participants = Depends(get_current_user), 
              session:Session = Depends(get_db)):
    token_str = token.invite_token
    #토큰 위조, 만료 여부 확인
    try:
        decoded = jwt.decode(token_str, JWT_SECRET_KEY, algorithms = [ALG], options={"require": ["exp"]})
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
    response = {"art_id": art.art_id, "title": art.title,
        "width": art.width, "height": art.height,
        "complete" : art.complete, "last_edit": art.last_edit}
    return response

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
def get_metadata(session:Session = Depends(get_db),
                 art:Arts = Depends(get_participant_art)):
    return {"art_id": art.art_id, "title": art.title,
        "width": art.width, "height": art.height,
        "complete" : art.complete, "last_edit": art.last_edit}

@router.patch("/projects/{art_id}", response_model = ArtResponse)
def update_metadata(change: ArtPatch,
                    session:Session = Depends(get_db),
                    art:Arts = Depends(get_participant_art)):
    #수정 사항 추출
    request = change.model_dump(exclude_unset=True)
    for feature, value in request.items():
        setattr(art, feature, value)

    session.commit()
    session.refresh(art)
    
    return {"art_id": art.art_id, "title": art.title,
        "width": art.width, "height": art.height,
        "complete" : art.complete, "last_edit": art.last_edit}

@router.delete("/projects/{art_id}/participants/me", status_code = 204)
async def leave_art(user:Participants = Depends(get_current_user),
               session:Session = Depends(get_db),
               art:Arts = Depends(get_participant_art)):
    
    #비동기로 DB처리(run in threadpool안 쓰면 이벤트루프 차지함)
    art_id = art.art_id
    user_id = user.user_id
    await run_in_threadpool(remove_link, session, user, art)
    await manager.kick(art_id, user_id)

@router.get("/projects/{art_id}/download", status_code = 200)
async def download(size:Literal["phone", "pc"], session:Session = Depends(get_db), art:Arts = Depends(get_participant_art)):
    #redis에서 최신 그림 읽기
    result = None
    try:
        result = await redis_client.get(get_key(art.art_id, "canvas"))
    except RedisError:
        pass
    #redis에서 읽기 실패한 경우 DB의 그림 읽어옴
    if result is None:
        tmp = await run_in_threadpool(session.get,ArtContent, art.art_id)
        result = tmp.painted
    #완성 확인
    if 0 in result:
        raise HTTPException(status_code = 409, detail = "doesn't completed yet")

    #비율 조절 및 byte 변환
    base_color = await run_in_threadpool(get_base_color, session)
    screen_w, screen_h = SCREEN_SIZES[size]
    img = await run_in_threadpool(make_result,result, art.width, art.height, base_color, screen_w, screen_h)
    
    #브라우저가 알아서 처리해줌
    return Response(
        content = img,
        media_type = "image/png",
        headers = {"Content-Disposition":f'attachment; filename="art_{art.art_id}_{size}.png"'}
    )
    
def remove_link(session:Session , user:Participants, art: Arts):
    #참가 중인 작품에서 본인 제거
    link = session.get(ParticipantsArt, (user.user_id, art.art_id))
    session.delete(link)
    
    #작품 참가자가 없는지 확인
    stmt = select(ParticipantsArt).where(ParticipantsArt.art_id == art.art_id)
    remain = session.scalars(stmt).first()
    
    #참가자 없으면 작품도 제거
    if remain is None:
        session.delete(art)
    
    session.commit()