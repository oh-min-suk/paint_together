from pydantic import BaseModel, Field
from typing import Literal

class PaintContent(BaseModel):
    x:int
    y:int
    color:int
    
class PaintMessage(BaseModel):
    type:Literal["paint"]
    content:PaintContent
