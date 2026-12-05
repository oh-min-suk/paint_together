from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional

#최초 Art 제작 요청 형식
class ProjectCreate(BaseModel):
    title:str = Field(min_length = 1, max_length = 50)
    width:int = Field(ge = 8, le = 128)
    height:int = Field(ge = 8, le = 128)

#POST, GET 처리 후 응답 형식
class ArtResponse(BaseModel):
    art_id:int
    title:str = Field(min_length = 1, max_length = 50)
    width:int = Field(ge = 8, le = 128)
    height:int = Field(ge = 8, le = 128)
    complete:bool = Field(default = False)
    last_edit:Optional[datetime]

#PATCH 요청 형식
class ArtPatch(BaseModel):
    title:str = Field(min_length = 1, max_length = 50, default = None)
    complete:bool = Field(default = None)