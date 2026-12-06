from PIL import Image, ImageOps
from image.exception import ImageAreaError
import math
import numpy as np
import cv2

PIXEL_LIMIT = 200
THRESHOLD1 = 200
THRESHOLD2 = 300

#윤곽 강도 단계 -> (threshold1, threshold2). 0은 윤곽 없음, 클수록 윤곽이 많아짐
EDGE_LEVELS = {
    0: None,
    1: (300, 400),
    2: (200, 300),
    3: (100, 200),
    4: (1, 100),
}

#격자 세밀도 단계 -> window 크기. 클수록 칸이 크고 격자가 거칠어짐
WINDOW_LEVELS = {
    0: 10,
    1: 15,
    2: 20,
    3: 25,
}

#이미지 회전 및 RGB변환
def image_preprocessing(img:Image.Image):
    #회전되어 있는 경우 다시 정렬
    img = ImageOps.exif_transpose(img)
    
    #투명 -> 흰색 변환 후 RGB로 변환
    background = Image.new("RGBA", img.size, (255, 255, 255, 255))
    result = Image.alpha_composite(background, img.convert("RGBA"))
    result = result.convert("RGB")
    
    return result

def crop_image(img:Image.Image, area:tuple[int, int, int, int], window_size:int) -> Image.Image:
    width, height = img.size
    (left, upper, right, lower) = area
    
    #좌표가 이미지 내에 있는지 확인
    if not (0 <= left < right <= width and 
            0 <= upper < lower <= height):
        raise ImageAreaError("invalid coordinate")
    
    #가로 세로 크기가 범위 내에 있는지 확인
    if not(window_size < right-left <= window_size * PIXEL_LIMIT and
           window_size < lower-upper <= window_size * PIXEL_LIMIT):
        raise ImageAreaError("invalid width or height")
    
    #이미지 잘라서 반환
    return img.crop(area)
        
def generate_pixel(img:Image.Image, window_size:int) -> np.ndarray:
    #결과 담을 배열 생성
    img_arr = np.array(img)
    width, height = img.size
    result_x = math.ceil(width/window_size)
    result_y = math.ceil(height/window_size)
    result_arr = np.zeros((result_y,result_x,3), dtype=np.uint8)
    
    x,y = 0,0
    #window_size x window_size의 window 내에서 median 추출
    while y < height:
        x = 0
        while x < width:
            area = img_arr[y:y+window_size, x:x+window_size, :]
            tmp = np.median(area, axis = (0,1))
            result_arr[y//window_size][x//window_size] = tmp
            x += window_size
        y += window_size
    
    #(y,x,c)
    return result_arr

def detect_edge(img_arr:np.ndarray,
                threshold1:int = THRESHOLD1,
                threshold2:int = THRESHOLD2) -> np.ndarray:
    #edge 추출
    gray = cv2.cvtColor(img_arr, cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(gray, threshold1, threshold2)
    
    #추출 결과 반영
    result = img_arr.copy()
    result[edges == 255] = [0,0,0]
    
    return result
    
def restore_size(img_arr:np.ndarray, ratio:int) -> Image.Image:
    result = Image.fromarray(img_arr)
    big = result.resize(size = (result.width*ratio, result.height*ratio),
                        resample = Image.Resampling.NEAREST)
    return big

def main():
    img = Image.open('test_img.png')
    img = image_preprocessing(img)
    window_size = WINDOW_LEVELS[3]
    img_origin = crop_image(img, (0,0,img.width,img.height), window_size)
    for j in range(4):
        img = generate_pixel(img_origin, WINDOW_LEVELS[j])
        for i in range(5):
            img_copy = img.copy()
            if(EDGE_LEVELS[i] is None):
                pass
            else:
                img_copy = detect_edge(img_copy, EDGE_LEVELS[i][0], EDGE_LEVELS[i][1])
            big = restore_size(img_copy, 10)
            big.save(f"w: {j} edge: {i}.png")
    

if __name__ == "__main__":
    main()