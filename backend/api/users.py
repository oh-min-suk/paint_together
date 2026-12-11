from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from pwdlib import PasswordHash

from db.session import get_db
from schemas.user import UserInfo, UserInfoResponse
from db.models import Participants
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