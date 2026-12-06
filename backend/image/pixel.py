from PIL import Image, ImageOps
from image.exception import ImageAreaError
import math
import numpy as np

WINDOW_SIZE = 20
PIXEL_LIMIT = 200

#이미지 회전 및 RGB변환
def image_preprocessing(img:Image.Image):
    #회전되어 있는 경우 다시 정렬
    img = ImageOps.exif_transpose(img)
    
    #투명 -> 흰색 변환 후 RGB로 변환
    background = Image.new("RGBA", img.size, (255, 255, 255, 255))
    result = Image.alpha_composite(background, img.convert("RGBA"))
    result = result.convert("RGB")
    
    return result

def crop_image(img:Image.Image, area:tuple[int, int, int, int]) -> Image.Image:
    width, height = img.size
    (left, upper, right, lower) = area
    
    #좌표가 이미지 내에 있는지 확인
    if not (0 <= left < right <= width and 
            0 <= upper < lower <= height):
        raise ImageAreaError("invalid coordinate")
    
    #가로 세로 크기가 범위 내에 있는지 확인
    if not(WINDOW_SIZE < right-left <= WINDOW_SIZE * PIXEL_LIMIT and
           WINDOW_SIZE < lower-upper <= WINDOW_SIZE * PIXEL_LIMIT):
        raise ImageAreaError("invalid width or height")
    
    #이미지 잘라서 반환
    return img.crop(area)
        
def generate_pixel(img:Image.Image):
    img_arr = np.array(img)
    width, height = img.size
    result_x = math.ceil(width/WINDOW_SIZE)
    result_y = math.ceil(height/WINDOW_SIZE)
    result_arr = np.zeros((result_y,result_x,3), dtype=np.uint8)
    
    x,y = 0,0
    
    while y < height:
        x = 0
        while x < width:
            area = img_arr[y:y+WINDOW_SIZE, x:x+WINDOW_SIZE, :]
            tmp = np.median(area, axis = (0,1)) 
            result_arr[y//WINDOW_SIZE][x//WINDOW_SIZE] = tmp
            x += WINDOW_SIZE
        y += WINDOW_SIZE
    
    return result_arr
            