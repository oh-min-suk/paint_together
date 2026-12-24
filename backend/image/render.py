from typing import Dict
from PIL import Image
import numpy as np
import math
import io

from image.quantize_color import restore_color
from image.pixel import restore_size

SCREEN_SIZES = {"phone": (1080, 2340), "pc": (1920, 1080)}

#다운로드하면 사용자가 칠한 것(1차원 array로 저장)을 2차원으로 변환
def to_grid(data: bytes, width: int, height: int) -> np.ndarray:
    if(len(data) != width * height):
        raise ValueError
    img = np.frombuffer(data, dtype = np.uint8)
    return img.reshape(height, width)

#이미지를 규격에 맞게 잘라냄
def fit_screen(grid: np.ndarray, base_color: Dict[int,int], screen_w: int, screen_h: int) -> Image.Image:
    height, width = grid.shape
    ratio = get_scale(width, height, screen_w, screen_h)
    
    #이미지 색칠하고, 확대
    colored_img = restore_color(grid, base_color)
    base_img = restore_size(colored_img, ratio)

    #남는 부분 잘라내기
    width, height = base_img.size
    h_margin = (height - screen_h) // 2
    w_margin = (width - screen_w) // 2
    
    area = (w_margin, h_margin, w_margin + screen_w, h_margin + screen_h)
    return base_img.crop(area)
    
#확대 비율 계산(화면 다 덮는 최소 정수 값)
def get_scale(width, height, screen_w, screen_h) -> int:
    w = math.ceil(screen_w / width)
    h = math.ceil(screen_h / height)
    return max(w, h)

def make_result(data: bytes, width: int, height: int, 
                base_color: Dict[int,int], screen_w: int, screen_h: int) -> bytes:
    grid = to_grid(data, width, height)
    result = fit_screen(grid, base_color, screen_w, screen_h)
    
    #img를 bytes로 변환해서 전송
    buf = io.BytesIO()
    result.save(buf, format = "PNG")
    result = buf.getvalue()
    return result