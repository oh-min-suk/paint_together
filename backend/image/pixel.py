from PIL import Image, ImageOps
from image.exception import ImageAreaError
import math
import numpy as np
import cv2

THRESHOLD1 = 200
THRESHOLD2 = 300

#윤곽 강도 단계 -> (threshold1, threshold2). 0은 윤곽 없음, 클수록 윤곽이 많아짐
EDGE_LEVELS = {
    0: None,
    1: (100, 200), #mild edge
    2: (70,150), #standard edge
    3: (70,90), #hard edge
}

#격자 세밀도 단계 -> window 크기. 클수록 칸이 크고 격자가 거칠어짐
WINDOW_LEVELS = {
    0: 10, #세밀
    1: 15, #중간
    2: 20  #러프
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

#이미지 자르기
def crop_image(img:Image.Image, area:tuple[int, int, int, int]) -> Image.Image:
    width, height = img.size
    (left, upper, right, lower) = area
    
    #좌표가 이미지 내에 있는지 확인
    if not (0 <= left < right <= width and 
            0 <= upper < lower <= height):
        raise ImageAreaError("invalid coordinate")
    
    #가로 세로 크기가 범위 내에 있는지 확인
    if not(WINDOW_LEVELS[2] < right-left <= 1600 and
           WINDOW_LEVELS[2] < lower-upper <= 1600):
        raise ImageAreaError("invalid width or height")
    
    #이미지 잘라서 반환
    return img.crop(area)
        
#이미지 픽셀화
def generate_pixel(img:Image.Image, window_size:int) -> np.ndarray:
    #결과 담을 배열 생성
    img_arr = np.array(img, dtype = np.float32)
    width, height = img_arr.shape[1], img_arr.shape[0]
    dw = (window_size - (width % window_size)) % window_size
    dh = (window_size - (height % window_size)) % window_size
    
    #window_size의 배수로 만들고 median 계산
    img_arr = np.pad(img_arr, ((0,dh), (0,dw), (0,0)), constant_values = np.nan)
    img_arr = img_arr.reshape((height+dh)//window_size, window_size, (width+dw)//window_size, window_size, 3)
    
    #nanmedian은 연산 속도 느려서 중심부는 median으로 처리 후 테두리만 nanmedian 사용
    if(dw == dh == 0):
        img_arr = np.median(img_arr, axis = (1,3))
    else:
        tmp = img_arr
        img_arr = np.zeros(((height+dh)//window_size, (width+dw)//window_size, 3))
        center_arr = np.median(tmp[0:-1,:,0:-1,:,:], axis = (1,3))
        btm_arr = np.nanmedian(tmp[-1:,:,0:-1,:,:], axis = (1,3))
        right_arr = np.nanmedian(tmp[:,:,-1:,:,:], axis = (1,3))
        
        img_arr[0:-1,0:-1,:] = center_arr
        img_arr[-1:,0:-1,:] = btm_arr
        img_arr[:,-1:,:] = right_arr
    
    #(y,x,c)
    return img_arr.astype(dtype = np.uint8)

#원본 이미지에서 edge 추출
def detect_edge(img_arr:np.ndarray,
                threshold1:int = THRESHOLD1,
                threshold2:int = THRESHOLD2,
                all:bool = False) -> np.ndarray:
    #edge 추출
    if all:
        gray = cv2.cvtColor(img_arr, cv2.COLOR_RGB2GRAY)
        blurred_image = cv2.GaussianBlur(gray,(0,0),3)
    else:
        blurred_image = cv2.GaussianBlur(img_arr,(0,0),3)
    edges = cv2.Canny(blurred_image, threshold1, threshold2)
    
    return edges/255

#이미지 확대
def restore_size(img_arr:np.ndarray, ratio:int) -> Image.Image:
    #ratio 배로 확대
    result = Image.fromarray(img_arr)
    big = result.resize(size = (result.width*ratio, result.height*ratio),
                        resample = Image.Resampling.NEAREST)
    return big

#원본에서 추출한 edge를 픽셀의 edge로 변환
def filter_edge(edge_arr:np.ndarray, window_size:int, ratio:float = 0.1) -> np.ndarray:
    #결과 담을 배열 생성
    width, height = edge_arr.shape[1], edge_arr.shape[0]
    dw = (window_size - (width % window_size)) % window_size
    dh = (window_size - (height % window_size)) % window_size
    
    #window_size의 배수로 만들고 mean 계산
    edge_arr = np.pad(edge_arr, ((0,dh), (0,dw)), constant_values = np.nan)
    edge_arr = edge_arr.reshape((height+dh)//window_size, window_size, (width+dw)//window_size, window_size)
    edge_arr = np.nanmean(edge_arr, axis = (1,3))
    edge_arr = (edge_arr > ratio)*255
    
    #(y,x,c)
    return edge_arr.astype(dtype = np.uint8)

#원본 픽셀아트와 edge 합치기
def add_edge(img_arr:np.ndarray, edge_arr:np.ndarray)->np.ndarray:
    #추출 결과 반영
    result = img_arr.copy()
    result[edge_arr == 255] = [0,0,0]
    return result

#원본 픽셀아트에 edge 추가
def apply_edge(original_img:np.ndarray,
               img_arr:np.ndarray, 
               window_size:int,
               threshold1:int = THRESHOLD1,
                threshold2:int = THRESHOLD2,
                filter_ratio:float = 0.05) -> np.ndarray:
    #rgb로 나눠서 edge 추출 후, 종합해서 한번 더 추출
    edge_r = detect_edge(img_arr[:,:,0], threshold1, threshold2)
    filtered_edge_r = filter_edge(edge_r,window_size,0.05)
    
    edge_g = detect_edge(img_arr[:,:,1], threshold1, threshold2)
    filtered_edge_g = filter_edge(edge_g,window_size,0.05)
    
    edge_b = detect_edge(img_arr[:,:,2], threshold1, threshold2)
    filtered_edge_b = filter_edge(edge_b,window_size,0.05)
    
    edge_all = detect_edge(img_arr, threshold1, threshold2, all = True)
    filtered_edge_all = filter_edge(edge_all,window_size,0.01)
    
    result = add_edge(original_img, filtered_edge_r)
    result = add_edge(result, filtered_edge_g)
    result = add_edge(result, filtered_edge_b)
    result = add_edge(result, filtered_edge_all)
    
    return result

def main():
    img = Image.open('test_img.png')
    img = image_preprocessing(img)
    '''
    edge = detect_edge(np.array(img),20,60)
    edge_1 = Image.fromarray(edge)
    edge_1.save("edge_test.png")
    edge_2 = filter_edge(edge,10,0.1)
    edge_2 = restore_size(edge_2,10)
    edge_2.save("edge_test_2.png")
    '''
    try:
        img_origin = crop_image(img, (0,0,img.width,img.height))
    except:
        print(f"img height: {img.height}, width: {img.width}")
        img_origin = crop_image(img, (0,0,1300,1300))
    finally:
        for j in range(3):
            img = generate_pixel(img_origin, WINDOW_LEVELS[j])
            for i in range(4):
                img_copy = img.copy()
                if(EDGE_LEVELS[i] is None):
                    result = img_copy
                    pass
                else:
                    result = apply_edge(img_copy, np.array(img_origin),WINDOW_LEVELS[j],EDGE_LEVELS[i][0],EDGE_LEVELS[i][1])
                big = restore_size(result, WINDOW_LEVELS[j])
                big.save(f"w: {j} edge: {i}.png")

if __name__ == "__main__":
    main()