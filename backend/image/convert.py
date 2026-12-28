import numpy as np
from PIL import Image
from typing import Dict, Tuple
from image.pixel import (
    image_preprocessing, crop_image, generate_pixel, apply_edge, restore_size,
    EDGE_LEVELS, WINDOW_LEVELS,
)
from image.exception import PaletteError, LevelError
from image.quantize_color import quantize_img, restore_color

#기본 이미지를 픽셀아트로 변환
def convert_to_pixel(base_img:Image.Image, base_color:Dict[int,int],
                     area:Tuple[int, int, int, int], window_level:int, edge_level:int):
    #palette 검사
    if 0x000000 not in base_color.values():
        raise PaletteError("invalid palette")
    
    if (window_level not in WINDOW_LEVELS.keys() or
        edge_level not in EDGE_LEVELS.keys()):
        raise LevelError("invalid level")
    
    #이미지 전처리
    processed_img = image_preprocessing(base_img)
    cropped_img = crop_image(processed_img, area)
    
    #픽셀 아트 변환
    base_pixel = generate_pixel(cropped_img, WINDOW_LEVELS[window_level])
    result = add_edge_n_quantize(base_pixel, np.array(cropped_img), base_color, edge_level, window_level)
    
    return result

def add_edge_n_quantize(base_pixel:np.ndarray, img_arr:np.ndarray, base_color:Dict[int,int], edge_level:int, window_level:int):
    if 0x000000 not in base_color.values():
        raise PaletteError("invalid palette")
    
    if (window_level not in WINDOW_LEVELS.keys() or
        edge_level not in EDGE_LEVELS.keys()):
        raise LevelError("invalid level")
    
    if edge_level != 0:
        base_pixel = apply_edge(base_pixel, img_arr, WINDOW_LEVELS[window_level],
                            EDGE_LEVELS[edge_level][0], EDGE_LEVELS[edge_level][1])
    
    #색상 양자화
    grid = quantize_img(base_pixel, base_color)
    
    return grid

def make_preview(base_img:Image.Image, base_color:Dict[int,int],
                 area:Tuple[int, int, int, int])->Dict[int,Dict[int,Image.Image]]:
    result = {}
    processed_img = image_preprocessing(base_img)
    cropped_img = crop_image(processed_img, area)
    cropped_arr = np.array(cropped_img)
    for window_level in WINDOW_LEVELS.keys():
        tmp = {}
        base_pixel = generate_pixel(cropped_img, WINDOW_LEVELS[window_level])
        for edge_level in EDGE_LEVELS.keys():
            grid = add_edge_n_quantize(base_pixel, cropped_arr, base_color, edge_level, window_level)
            colored_pixel = restore_color(grid, base_color)
            expanded_pixel = restore_size(colored_pixel, WINDOW_LEVELS[window_level])
            tmp[edge_level] = expanded_pixel
        result[window_level] = tmp
    return result