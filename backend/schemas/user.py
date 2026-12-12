from pydantic import BaseModel, Field
from typing import Optional

class UserInfo(BaseModel):
    user_id:str = Field(min_length = 4, max_length = 20)
    password:str = Field(min_length = 8, max_length = 64)
    nickname:Optional[str] = Field(min_length = 1, max_length = 20, default = None)

class UserInfoResponse(BaseModel):
    user_id:str = Field(min_length = 4, max_length = 20)
    nickname:Optional[str] = Field(min_length = 1, max_length = 20, default = None)

class LogInInfo(BaseModel):
    user_id:str = Field(min_length = 4, max_length = 20)
    password:str = Field(min_length = 8, max_length = 64)

class JWTResponse(BaseModel):
    access_token:str
    token_type:str