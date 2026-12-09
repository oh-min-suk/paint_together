from db.session import SessionLocal
from db.models import Color
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import List, Dict

#기본 64색 seed
seed_colors = {
    1: 0x000000, 2: 0xFFFFFF, 3: 0x404040, 4: 0x808080,
    5: 0xC0C0C0, 6: 0x8B1A1A, 7: 0xE02020, 8: 0xFF8A8A,
    9: 0xE86A10, 10: 0xFFB347, 11: 0xF5D000, 12: 0xFFF3A0,
    13: 0x2E7D32, 14: 0x4CAF50, 15: 0xA5D66E, 16: 0x006D77,
    17: 0x2EC4B6, 18: 0x1A237E, 19: 0x1E63D6, 20: 0x6EB5FF,
    21: 0xBFE3FF, 22: 0x5B2A86, 23: 0x9C5BD9, 24: 0xD9B8F5,
    25: 0xC2185B, 26: 0xFF5FA2, 27: 0xFFC4DD, 28: 0x5C3A21,
    29: 0xA0693A, 30: 0xC98A5B, 31: 0xE0B48C, 32: 0xF2D2B6,
    33: 0x202020, 34: 0x606060, 35: 0xA0A0A0, 36: 0xE0E0E0,
    37: 0xB22222, 38: 0xB34700, 39: 0xB89B00, 40: 0xC6E04A,
    41: 0x1B4D2B, 42: 0x7FCF9A, 43: 0x8FE3DC, 44: 0x004A8F,
    45: 0x00A8E8, 46: 0x2E1A47, 47: 0xB5179E, 48: 0x7A1F4B,
    49: 0x3B2314, 50: 0x7A4A2A, 51: 0x9A7B4F, 52: 0x8D5B3B,
    53: 0xD9A27E, 54: 0xEBC3A1, 55: 0xF8E1CC, 56: 0xF7C6B7,
    57: 0x6B6B2F, 58: 0x3E5C3A, 59: 0xFCE9C0, 60: 0xE8B04A,
    61: 0x4A5A7A, 62: 0x9AA9C4, 63: 0x7A6A63, 64: 0xBFB0A8,
    65: 0x2F3E55, 66: 0x6F85A6, 67: 0xB8C7DA, 68: 0x3C5E60,
    69: 0x5E8A8E, 70: 0x9FC0C0, 71: 0x4E6B4E, 72: 0x7E9A7E,
    73: 0xA8BFA0, 74: 0x4B413D, 75: 0x9A8C80, 76: 0xC8B89A,
    77: 0xE2D6BD, 78: 0xA88890, 79: 0xD0B8BC, 80: 0x7C6F94,
    81: 0xB5ABC6, 82: 0x8A8A5A, 83: 0xB5B58A, 84: 0xDCE4EA,
    85: 0xEEE6DA, 86: 0x2B3A3A, 87: 0x6E7F8D, 88: 0x9C8F9C,
}

#DB에 이미 존재하는 색 조회
def get_existing_color(session: Session)->List[Color]:
    stmt = select(Color)
    result = session.execute(stmt).scalars().all()
    return result
    
def except_existing_color(db_colors:List[Color])->Dict[int,int]:
    seed = seed_colors.copy()
    for existing_color in db_colors:
        #이미 DB에 있는 색은 seed에서 제거
        color_num = existing_color.color_num
        if color_num in seed.keys():
            if seed[color_num] == existing_color.color_code:
                seed.pop(existing_color.color_num,None)
            else:
                raise Exception("color code and num mismatch")
    return seed
            
            
def set_seed_color(session : Session,seed : Dict[int,int]):
    seed_color = [Color(color_num = key, color_code = value) 
                  for key, value in seed.items()]
    session.add_all(seed_color)
    session.commit()
    
def main():
    session = SessionLocal()
    
    try:
        existing_color = get_existing_color(session)
        seed_dict = except_existing_color(existing_color)
        set_seed_color(session, seed_dict)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
    
if __name__ == "__main__":
    main()