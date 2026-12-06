from PIL import Image, ImageOps
from image.exception import ImageAreaError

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

def crop_image(img:Image.Image, area:tuple[int, int, int, int]):
    width, height = img.size
    (left, upper, right, lower) = area
    
    #좌표가 이미지 내에 있는지 확인
    if not (0 <= left < right <= width and 
            0 <= upper < lower <= height):
        raise ImageAreaError("invalid coordinate")
    
    #가로 세로 크기가 범위 내에 있는지 확인
    if not(right-left <= WINDOW_SIZE * PIXEL_LIMIT and
           lower-upper <= WINDOW_SIZE * PIXEL_LIMIT):
        raise ImageAreaError("invalid width or height")
    
    return img.crop(area)
        
    