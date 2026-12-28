import time
import statistics
import random
from PIL import Image
from io import BytesIO
import base64

from db.color_seed import seed_colors
from image.convert import make_preview
from image.render import make_result, SCREEN_SIZES
from db.color_util import get_base_color
from db.session import SessionLocal

ITERATION = 5

def examine_func(func, params):
    records = []
    result = None
    for i in range(ITERATION):
        start = time.perf_counter()
        result = func(*params)
        end = time.perf_counter()
        records.append(end-start)
    _max = max(records)
    median = statistics.median(records)
    _min = min(records)
    print(f"---------{func.__name__}-----------")
    print(f"최대: {_max:.5f}, 중간: {median:.5f}, 최소: {_min:.5f}")
    return result
    
def encode_img(previews):
    for win, imgs in previews.items():
            for edge, preview in imgs.items():
                #문자열 변환
                buffer = BytesIO()
                preview.save(buffer,format="PNG")
                png_bytes = buffer.getvalue()
                encoded = base64.b64encode(png_bytes)
                img_string = encoded.decode("utf-8")

#칸마다 팔레트 번호를 무작위로 골라 칠한 완성 그림
#단색이면 PNG 압축이 너무 쉬워 다운로드 시간이 실제보다 짧게 나오므로, 여러 색이 섞인 그림으로 잼
def make_painted(width, height):
    numbers = list(seed_colors.keys())
    return bytes(random.choice(numbers) for _ in range(width * height))

def main():
    #샘플 이미지 및 편집 영역 생성
    sample = Image.open(path)
    area = (0,0,1600,1600)
    
    #make_preview 테스트
    params = (sample, seed_colors, area)
    previews = examine_func(make_preview, params)
    
    print("encode previews")
    examine_func(encode_img, (previews,))

    #window(10·15·20) 어느 것으로도 나누어떨어지지 않는 영역
    print("make_preview 1597x1597")
    examine_func(make_preview, (sample, seed_colors, (0,0,1597,1597)))

    #다운로드 테스트
    samples = (("big", 160, 160),
               ("small", 30, 40))
    frames = (("PC", SCREEN_SIZES["pc"]),
             ("PHONE", SCREEN_SIZES["phone"]))
    
    for label, width, height in samples:
        for frame, size in frames:
            params = (make_painted(width, height), width, height, 
                      seed_colors, size[0], size[1])
            
            print(f"{label} image / {frame} frame")
            examine_func(make_result, params)
            
    #get_base_color 테스트
    session = SessionLocal()
    try:
        examine_func(get_base_color, (session,))
    finally:
        session.close()

if __name__ == "__main__":
    main()