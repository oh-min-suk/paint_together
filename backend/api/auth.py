from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
from db.session import get_db
import jwt

from config.settings import JWT_SECRET_KEY
from db.models import Participants

TTL = 1
ALG = "HS256"
bearer = HTTPBearer()

def get_current_user(token = Depends(bearer), session:Session = Depends(get_db)):
    token_str = token.credentials
    #위조, 만료 여부 확인
    try:
        decoded = jwt.decode(token_str, JWT_SECRET_KEY, algorithms = [ALG])
    except jwt.InvalidTokenError:
        raise HTTPException(status_code = 401, detail = "invalid token")
    
    #사용자 존재 여부 확인
    user = session.get(Participants, decoded["sub"])
    if user is None:
        raise HTTPException(status_code = 401, detail = "invalid token")
    
    return user
    
    