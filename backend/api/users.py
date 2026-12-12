from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from pwdlib import PasswordHash
from datetime import datetime, timedelta, timezone
import jwt

from db.session import get_db
from schemas.user import UserInfo, UserInfoResponse, LogInInfo, JWTResponse
from db.models import Participants
from config.settings import JWT_SECRET_KEY
from api.auth import get_current_user, AUTH_TTL, ALG
router = APIRouter()

@router.post("/users",response_model = UserInfoResponse, status_code = 201)
def enroll_user(info:UserInfo, session:Session = Depends(get_db)):
    #이미 존재하는 id인지 확인
    exist = session.get(Participants, info.user_id)
    if exist is not None:
        raise HTTPException(status_code = 409, detail = f"{info.user_id} already exists")
    
    #hashed pw 제작
    password_hash = PasswordHash.recommended()
    hashed_pw = password_hash.hash(info.password)
    
    #Participants 객체 생성
    user = Participants(user_id = info.user_id, hash_pw = hashed_pw,
                        nickname = info.nickname)
    
    session.add(user)
    session.commit()
    session.refresh(user)
    
    return {"user_id":user.user_id, "nickname":user.nickname}

@router.post("/login", status_code = 200, response_model = JWTResponse)
def make_JWT(log_info:LogInInfo, session:Session = Depends(get_db)):
    user = session.get(Participants, log_info.user_id)
    if user is None:
        raise HTTPException(status_code = 401, detail = "invalid id or password")
    
    #hash pw 검증
    password_hash = PasswordHash.recommended()
    verified = password_hash.verify(log_info.password, user.hash_pw)
    
    if not verified:
        raise HTTPException(status_code = 401, detail = "invalid id or password")
    
    #JWT 발급
    token = jwt.encode({"sub": user.user_id, 
                "exp": datetime.now(timezone.utc) + timedelta(hours = AUTH_TTL)}
               , JWT_SECRET_KEY, algorithm= ALG)
    
    return {"access_token": token, "token_type": "bearer"}

@router.get("/users/me", status_code = 200, response_model = UserInfoResponse)
def verify_JWT(user:Participants = Depends(get_current_user)):
    return {"user_id":user.user_id, "nickname":user.nickname}