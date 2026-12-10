import pytest
from fastapi.testclient import TestClient
from api.api import app
from PIL import Image
from io import BytesIO
from image.quantize_color import get_rgb, distance, quantize_img
from db.color_seed import seed_colors
import numpy as np

client = TestClient(app)

def make_image(size:int, width:int, height:int, format:str, color:str = "RGB") -> BytesIO:
    img = Image.new(color, (width, height))
    #MB단위
    buffer = BytesIO(b"\x00" * size * 1024 * 1024)
    img.save(buffer, format = format)
    buffer.seek(0)
    return buffer

def test_get_img_success(monkeypatch):
    #팔레트를 DB 대신 시드 색상으로 교체 (DB 없이 실행)
    monkeypatch.setattr("api.image.get_base_color", lambda session: seed_colors)

    #정상 PNG, JPEG (좌표 400x300이 들어가는 크기)
    png = make_image(1, 400, 300, "PNG")
    jpeg = make_image(1, 400, 300, "JPEG")
    
    png_result = client.post("/image", files = {"file":("png_file", png.getvalue(), "PNG")},
                             data={"left": 0,"upper": 0,"right": 400,"lower": 300})
    jpeg_result = client.post("/image", files = {"file":("jpeg_file", jpeg.getvalue(), "JPEG")},
                              data={"left": 0,"upper": 0,"right": 400,"lower": 300})
    
    assert png_result.status_code == 200
    assert jpeg_result.status_code == 200

def test_get_img_area_fail(monkeypatch):
    monkeypatch.setattr("api.image.get_base_color", lambda session: seed_colors)

    #영역이 이미지를 벗어남
    png = make_image(0, 100, 100, "PNG")
    result = client.post("/image", files = {"file":("png_file", png.getvalue(), "PNG")},
                         data={"left": 0,"upper": 0,"right": 400,"lower": 300})

    assert result.status_code == 422
    assert result.json()["detail"] == "change the area"

def test_get_img_fail():
    #fake
    fake = BytesIO(b"This is a text file.")
    fake_result = client.post("/image", files = {"file":("fake_file", fake.getvalue(), "PNG")},
                              data={"left": 0,"upper": 0,"right": 400,"lower": 300})
    assert fake_result.status_code == 422
    
    #GIF
    gif = make_image(1, 10, 10, "GIF")
    gif_result = client.post("/image", files = {"file":("gif_file", gif.getvalue(), "GIF")},
                             data={"left": 0,"upper": 0,"right": 400,"lower": 300})
    assert gif_result.status_code == 422
    
    #width, height 위반
    wide = make_image(1, 5001, 1, "PNG")
    high = make_image(1, 1, 5001, "PNG")
    wide_result = client.post("/image", files = {"file":("wide_file", wide.getvalue(), "PNG")},
                              data={"left": 0,"upper": 0,"right": 400,"lower": 300})
    high_result = client.post("/image", files = {"file":("high_file", high.getvalue(), "PNG")},
                              data={"left": 0,"upper": 0,"right": 400,"lower": 300})
    assert wide_result.status_code == 413
    assert high_result.status_code == 413

    #용량 위반
    large = make_image(11, 1, 1, "PNG")
    large_result = client.post("/image", files = {"file":("large_file", large.getvalue(), "PNG")},
                               data={"left": 0,"upper": 0,"right": 400,"lower": 300})
    assert large_result.status_code == 413
    
    #압축 해제시 용량 위반
    bomb = make_image(1, 20000, 20000, "PNG", color = "L")
    bomb_result = client.post("/image", files = {"file":("bomb_file", bomb.getvalue(), "PNG")},
                              data={"left": 0,"upper": 0,"right": 400,"lower": 300})
    assert bomb_result.status_code == 413

def make_grid(pixels):
    #pixels: [[(r,g,b), ...], ...] -> (H, W, 3) uint8 격자
    return np.array(pixels, dtype=np.uint8)

def test_quantize_success():
    #번호에 빈칸이 있고, 딕셔너리 순서도 번호 순서가 아님
    palette = {7: 0x000000, 3: 0x0000FF, 1: 0xFF0000, 2: 0x00FF00}
    grid = make_grid([[(0xFF,0x10,0x10), (0x10,0xFF,0x10), (0x10,0x10,0xFF), (1,1,2)]])

    result = quantize_img(grid, palette)
    assert np.array_equal(result, np.array([[1, 2, 3, 7]]))

def test_quantize_shape_and_dtype():
    palette = {1: 0x000000, 2: 0xFFFFFF}
    grid = make_grid([[(0,0,0), (255,255,255), (0,0,0)],
                      [(255,255,255), (0,0,0), (255,255,255)]])

    result = quantize_img(grid, palette)
    assert result.shape == (2, 3)
    assert result.dtype == np.uint8 #ANSWER는 칸당 1바이트

def test_quantize_no_uint8_underflow():
    #(100,100,100)은 (60,60,60)(거리 4800)보다 (120,120,120)(거리 1200)에 가까움
    #uint8로 계산하면 100-120이 236으로 돌아 제곱까지 틀어져 (60,60,60)이 뽑힘
    palette = {1: 0x3C3C3C, 2: 0x787878}
    grid = make_grid([[(100,100,100)]])

    result = quantize_img(grid, palette)
    assert result[0][0] == 2

def test_quantize_does_not_modify_input():
    palette = {1: 0x000000, 2: 0xFFFFFF}
    grid = make_grid([[(10,10,10), (240,240,240)]])
    before = grid.copy()

    quantize_img(grid, palette)
    assert np.array_equal(grid, before)
    assert grid.dtype == np.uint8

def test_distance_unsupported_metric():
    grid = make_grid([[(0,0,0)]])
    palette = np.array([[0,0,0]])
    with pytest.raises(ValueError):
        distance(grid, palette, metric = "unknown")

def test_get_rgb_order_matches():
    num, rgb = get_rgb({5: 0x010203, 2: 0xFFEEDD})
    assert list(num) == [5, 2]
    assert rgb.tolist() == [[1, 2, 3], [255, 238, 221]]
