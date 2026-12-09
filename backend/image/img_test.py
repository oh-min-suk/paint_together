import numpy as np
from PIL import Image

from image.pixel import (
    image_preprocessing, crop_image, generate_pixel, apply_edge, restore_size,
    EDGE_LEVELS, WINDOW_LEVELS,
)
from image.quantize_color import get_rgb, quantize_img, restore_color
from db.color_seed import seed_colors

#R,G,B를 각각 levels단계로 균등하게 나눈 팔레트 {번호: 정수 코드}. 번호는 1부터
def make_uniform_palette(levels: int) -> dict[int, int]:
    steps = [round(i * 255 / (levels - 1)) for i in range(levels)]
    palette = {}
    num = 1
    for r in steps:
        for g in steps:
            for b in steps:
                palette[num] = (r << 16) | (g << 8) | b
                num += 1
    return palette

def main():
    img = Image.open('test_img.png')
    img = image_preprocessing(img)
    try:
        img_origin = crop_image(img, (0,0,img.width,img.height))
    except:
        print(f"img height: {img.height}, width: {img.width}")
        img_origin = crop_image(img, (0,0,1300,1300))
    finally:
        raw_pixel = generate_pixel(img_origin, WINDOW_LEVELS[0])
        #edged_img = apply_edge(raw_pixel, np.array(img_origin)
        #           ,WINDOW_LEVELS[0],EDGE_LEVELS[1][0],EDGE_LEVELS[1][1])
        quantized_img = quantize_img(raw_pixel, seed_colors)
        colored_img = restore_color(quantized_img, seed_colors)
    
        big = restore_size(colored_img, WINDOW_LEVELS[0])
        big.save("test.png")

if __name__ == "__main__":
    main()