import numpy as np
from typing import Dict, Tuple
import cv2

#DB에서 읽어온 값에서 RGB 추출
def get_rgb(base:Dict[int,int])-> Tuple[np.ndarray, np.ndarray]:
    color_num = []
    color_code = []
    mask = 0xFF
    
    #r,g,b값 추출
    for num, code in base.items():
        b = code & mask
        g = (code >> 8) & mask
        r = (code >> 16) & mask
        
        color_num.append(num)
        color_code.append((r,g,b))
    
    return np.array(color_num), np.array(color_code)
    
#사용자 이미지와 DB에 있는 색 간의 유사도 계산
def distance(target:np.ndarray, palette:np.ndarray,
             metric:str = "euclidean")->np.ndarray:
    #euclidean distance 계산
    if(metric == "euclidean"):
        h, w, c = target.shape
        picture = np.reshape(target, (h,w,1,3))
        
        picture = picture.astype(np.int32)
        palette = palette.astype(np.int32)
        dist = np.sum(np.square(picture - palette), axis = 3)
        return dist
    #Lab distance 계산
    elif(metric == "lab"):
        picture = target.astype(np.float32)/255
        palette = palette.astype(np.float32)/255
        
        h, c = palette.shape
        palette = np.reshape(palette, (1,h,3))
        
        picture = cv2.cvtColor(picture, cv2.COLOR_RGB2Lab)
        palette = cv2.cvtColor(palette, cv2.COLOR_RGB2Lab)
        
        h, w, c = target.shape
        picture = np.reshape(picture, (h,w,1,3))
        
        t, h, c = palette.shape
        palette = np.reshape(palette, (h,3))
        
        dist = np.sum(np.square(picture - palette), axis = 3)
        return dist
    else:
        raise ValueError("do not support that metric")

#유사도 기반 색상 양자화
def quantize_img(target:np.ndarray, base:Dict[int,int]) -> np.ndarray:
    color_num, color_code = get_rgb(base)
    dist = distance(target, color_code, metric = "lab")
    quant_img = color_num[np.argmin(dist, axis = 2)].astype(np.uint8)
    return quant_img

def restore_color(target:np.ndarray, base:Dict[int,int]) -> np.ndarray:
    color_num, color_code = get_rgb(base)
    color_map = np.zeros((256,3),dtype = np.uint8)
    color_map[color_num] = color_code
    return color_map[target]
        
    