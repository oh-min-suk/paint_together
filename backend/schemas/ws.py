from pydantic import BaseModel, Field
from typing import Literal

class PaintContent(BaseModel):
    x:int
    y:int
    color:int
    
class PaintMessage(BaseModel):
    type:Literal["paint"]
    content:PaintContent

class ChatMessage(BaseModel):
    type:Literal["chat"]
    content:str = Field(min_length = 1, max_length = 200)

class MoveContent(BaseModel):
    x:int
    y:int

class MoveMessage(BaseModel):
    type:Literal["move"]
    content:MoveContent

class SelectMessage(BaseModel):
    type:Literal["select"]
    content:int

class TookMessage(BaseModel):
    type:Literal["took"]
    content:float = Field(allow_inf_nan=False)