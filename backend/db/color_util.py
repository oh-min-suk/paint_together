from db.models import Color
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Dict

def get_base_color(session:Session)->Dict[int,int]:
    result = {}
    
    #COLOR TABLE에 존재하는 모든 행을 객체로 긁어옴
    stmt = select(Color)
    select_result = session.execute(stmt).scalars().all()
    
    #Dictionary로 변환
    for obj in select_result:
        color_num = obj.color_num
        color_code = obj.color_code
        result[color_num] = color_code
    
    return result
        
    