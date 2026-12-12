from pydantic import BaseModel, Field
from datetime import datetime
from typing import Annotated, Optional, Dict, List

#최초 Art 제작 요청 형식
class ProjectCreate(BaseModel):
    title:str = Field(min_length = 1, max_length = 50)
    upper:int = Field(ge = 0, le = 5000)
    left:int = Field(ge = 0, le = 5000)
    lower:int = Field(ge = 0, le = 5000)
    right:int = Field(ge = 0, le = 5000)
    window_level:int = Field(ge = 0, le = 2)
    edge_level:int = Field(ge = 0, le = 3)

#POST, GET 처리 후 응답 형식
class ArtResponse(BaseModel):
    art_id:int
    title:str = Field(min_length = 1, max_length = 50)
    complete:bool = Field(default = False)
    last_edit:Optional[datetime]
    width:int
    height:int

#PATCH 요청 형식
class ArtPatch(BaseModel):
    title:str = Field(min_length = 1, max_length = 50, default = None)
    complete:bool = Field(default = None)

#작품 내용 조회
class ArtGet(BaseModel):
    art_id: int
    width: int
    height: int
    palette: Dict[int,int]
    answer: str
    painted: str

class InviteResponse(BaseModel):
    invite_token:str

class InviteRequest(BaseModel):
    invite_token:str
    
class ArtResponses(BaseModel):
    projects:List[ArtResponse]