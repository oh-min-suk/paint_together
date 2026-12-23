from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
from db.session import get_db
import jwt

from config.settings import JWT_SECRET_KEY
from db.models import Participants, Arts, ParticipantsArt

AUTH_TTL = 1
INVITE_TTL = 24
ALG = "HS256"
bearer = HTTPBearer()

#user authentification
def get_current_user(token = Depends(bearer), session:Session = Depends(get_db)):
    token_str = token.credentials
    user = get_user_by_token(token_str, session)
    return user

#권한 있는 사람만 art_id활용 조회 가능하게 함
def get_participant_art(art_id:int, 
                        user:Participants = Depends(get_current_user), 
                        session:Session=Depends(get_db)):
    art = session.get(Arts, art_id)
    #작품이 없는 경우
    if art is None:
        raise HTTPException(status_code = 404, detail = f"art_id = {art_id} doesn't exist")

    #작품의 참여자가 아닌 경우
    link = session.get(ParticipantsArt,(user.user_id, art_id))
    if link is None:
        raise HTTPException(status_code = 403, detail = f"not invited user for art_id: {art_id}")

    #권한 확인된 경우
    return art
        

def make_token(identity:str, ttl:int, _type:str = "auth"):
    #ttl은 시간단위
    if(_type == "auth"):
        payload = {"sub":identity,
                "exp":datetime.now(timezone.utc) + timedelta(hours = ttl)}
    if(_type == "invite"):
        payload = {"art_id":identity,
                   "type":"invite",
                "exp":datetime.now(timezone.utc) + timedelta(hours = ttl)}
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm= ALG)
    
def get_user_by_token(token_str, session):
    #위조, 만료 여부 확인
    try:
        decoded = jwt.decode(token_str, JWT_SECRET_KEY, algorithms = [ALG])
    except jwt.InvalidTokenError:
        raise HTTPException(status_code = 401, detail = "invalid token")
    
    #사용자 존재 여부 확인
    try:
        user = session.get(Participants, decoded["sub"])
    except KeyError:
        raise HTTPException(status_code = 401, detail = "invalid token")
    if user is None:
        raise HTTPException(status_code = 401, detail = "invalid token")
    
    return user