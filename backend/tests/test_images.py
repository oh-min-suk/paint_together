import base64
import pytest
from fastapi.testclient import TestClient
from api.api import app
from PIL import Image, ImageDraw
from io import BytesIO
from image.quantize_color import get_rgb, distance, quantize_img, restore_color
from image.render import to_grid, get_scale, fit_screen, SCREEN_SIZES
from db.color_seed import seed_colors
from image.pixel import crop_image, restore_size, generate_pixel, apply_edge, WINDOW_LEVELS, EDGE_LEVELS
from image.exception import ImageAreaError, PaletteError, LevelError
from image.convert import convert_to_pixel, make_preview
import numpy as np

client = TestClient(app)

#400x300 영역의 window 단계별 미리보기 크기 (칸 수는 올림, 크기는 칸 수 x 칸 크기)
#0: 10px -> 40x30칸, 1: 15px -> 27x20칸, 2: 20px -> 20x15칸
PREVIEW_SIZES = {0: (400, 300), 1: (405, 300), 2: (400, 300)}

def make_image(size:int, width:int, height:int, format:str, color:str = "RGB") -> BytesIO:
    img = Image.new(color, (width, height))
    #MB단위
    buffer = BytesIO(b"\x00" * size * 1024 * 1024)
    img.save(buffer, format = format)
    buffer.seek(0)
    return buffer

def test_get_img_success(monkeypatch):
    #팔레트를 DB 대신 시드 색상으로 교체 (DB 없이 실행)
    monkeypatch.setattr("api.previews.get_base_color", lambda session: seed_colors)

    #정상 PNG, JPEG (좌표 400x300이 들어가는 크기)
    png = make_image(1, 400, 300, "PNG")
    jpeg = make_image(1, 400, 300, "JPEG")
    
    png_result = client.post("/image", files = {"file":("png_file", png.getvalue(), "PNG")},
                             data={"left": 0,"upper": 0,"right": 400,"lower": 300})
    jpeg_result = client.post("/image", files = {"file":("jpeg_file", jpeg.getvalue(), "JPEG")},
                              data={"left": 0,"upper": 0,"right": 400,"lower": 300})
    
    assert png_result.status_code == 200
    assert jpeg_result.status_code == 200
    assert len(png_result.json()["previews"]) == 12
    assert len(jpeg_result.json()["previews"]) == 12

    #미리보기는 칠하는 화면과 같도록 자르지 않음
    #base64 하나에는 PNG가 하나만 있어야 함 (버퍼를 재사용하면 여러 개가 이어 붙음)
    for preview in png_result.json()["previews"]:
        raw = base64.b64decode(preview["image"])
        assert raw.count(b"IEND") == 1
        assert Image.open(BytesIO(raw)).size == PREVIEW_SIZES[preview["window_level"]]

def test_get_img_partial_area(monkeypatch):
    monkeypatch.setattr("api.previews.get_base_color", lambda session: seed_colors)

    #흰 이미지의 가운데 일부를 영역으로 선택
    buffer = BytesIO()
    Image.new("RGB", (800, 600), "white").save(buffer, format = "PNG")
    result = client.post("/image", files = {"file":("png_file", buffer.getvalue(), "PNG")},
                         data={"left": 100,"upper": 50,"right": 500,"lower": 350})

    assert result.status_code == 200
    for preview in result.json()["previews"]:
        decoded = Image.open(BytesIO(base64.b64decode(preview["image"])))
        assert decoded.size == PREVIEW_SIZES[preview["window_level"]]
        #흰 영역만 변환했으므로 전부 흰색이어야 함
        assert decoded.getextrema() == ((255, 255), (255, 255), (255, 255))

def test_get_img_area_fail(monkeypatch):
    monkeypatch.setattr("api.previews.get_base_color", lambda session: seed_colors)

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

#칠한 그림(bytes) -> (height, width) 격자, 위치는 y*width+x
def test_to_grid_shape_and_position():
    width, height = 3, 2
    data = bytes([1, 2, 3, 4, 5, 6])
    grid = to_grid(data, width, height)
    assert grid.shape == (height, width)
    assert grid.dtype == np.uint8
    #(x=2, y=0)은 2번째, (x=0, y=1)은 3번째 바이트
    assert grid[0][2] == 3
    assert grid[1][0] == 4

def test_to_grid_wrong_length():
    #칸 수와 길이가 다르면 reshape 전에 거절
    with pytest.raises(ValueError):
        to_grid(bytes(5), 3, 2)
    with pytest.raises(ValueError):
        to_grid(bytes(7), 3, 2)

#80x60칸: PC는 가로 기준 24배, 폰은 세로 기준 39배
def test_get_scale():
    assert get_scale(80, 60, 1920, 1080) == 24
    assert get_scale(80, 60, 1080, 2340) == 39
    #나누어떨어지지 않으면 올림 (1080/80 = 13.5 -> 14)
    assert get_scale(80, 2340, 1080, 2340) == 14
    #나누어떨어지면 그대로
    assert get_scale(10, 10, 100, 50) == 10

def test_fit_screen_size_and_center():
    palette = {1: 0xFF0000, 2: 0x0000FF}
    #가로 3칸: 가운데 칸만 빨강. 4x4 화면 -> 4배 확대(12x4) 후 가운데 4x4
    grid = np.array([[2, 1, 2]], dtype = np.uint8)
    result = fit_screen(grid, palette, 4, 4)
    assert result.size == (4, 4)
    arr = np.array(result)
    #가로 넘침 8픽셀 -> 왼쪽 4픽셀을 잘라 가운데 칸(빨강) 전체가 남음
    assert (arr == [255, 0, 0]).all()

def test_fit_screen_exact_wallpaper_sizes():
    palette = {1: 0x000000}
    grid = np.ones((60, 80), dtype = np.uint8)
    for screen in SCREEN_SIZES.values():
        assert fit_screen(grid, palette, *screen).size == screen

def test_img_size_out_of_range():
    img = Image.new("RGB", (2000, 2000))
    #경계 바로 바깥: 20px 이하, 1600px 초과 (가로·세로 각각)
    out_areas = [(0, 0, 20, 21), (0, 0, 21, 20),
                 (0, 0, 1601, 100), (0, 0, 100, 1601)]

    for area in out_areas:
        with pytest.raises(ImageAreaError):
            crop_image(img, area)

def test_img_size_in_range():
    img = Image.new("RGB", (2000, 2000))
    #경계 바로 안쪽: 21px, 1600px는 허용
    for size in (21, 1600):
        assert crop_image(img, (0, 0, size, size)).size == (size, size)

def test_convert_palette_without_black():
    img = Image.new("RGB", (100, 100))
    #검정(윤곽 색)이 없는 팔레트
    palette = {1: 0xFFFFFF, 2: 0xFF0000}
    with pytest.raises(PaletteError):
        convert_to_pixel(img, palette, (0, 0, 100, 100), 0, 0)

def test_convert_invalid_level():
    img = Image.new("RGB", (100, 100))
    palette = {1: 0x000000, 2: 0xFFFFFF}
    #(window_level, edge_level): 각 단계 범위 바로 바깥
    for levels in [(3, 0), (-1, 0), (0, 4), (0, -1)]:
        with pytest.raises(LevelError):
            convert_to_pixel(img, palette, (0, 0, 100, 100), *levels)

#그라데이션 바탕 + 여러 색 도형 + 검은 선: 윤곽(Canny)이 실제로 잡히고 색도 여러 개인 사진 같은 그림
def make_photo_like(width:int, height:int) -> Image.Image:
    arr = np.zeros((height, width, 3), dtype = np.uint8)
    arr[:, :, 0] = np.linspace(0, 255, width, dtype = np.uint8)[None, :]
    arr[:, :, 1] = np.linspace(0, 255, height, dtype = np.uint8)[:, None]
    arr[:, :, 2] = 128
    img = Image.fromarray(arr)
    draw = ImageDraw.Draw(img)
    draw.rectangle((40, 30, 180, 150), fill = (220, 40, 40))
    draw.ellipse((200, 60, 360, 220), fill = (30, 160, 60))
    draw.line((0, 280, width, 20), fill = (0, 0, 0), width = 6)
    return img

def test_preview_matches_convert():
    #미리보기는 전처리·자르기·median을 재사용하도록 바뀜 -> 12가지 모두 하나씩 변환한 결과와 픽셀 단위로 같아야 함
    img = make_photo_like(430, 320)
    #410x305: 어느 window로도 나누어떨어지지 않아 가장자리의 덜 찬 칸까지 확인
    area = (10, 5, 420, 310)
    previews = make_preview(img, seed_colors, area)

    for window_level, window_size in WINDOW_LEVELS.items():
        for edge_level in EDGE_LEVELS.keys():
            grid = convert_to_pixel(img, seed_colors, area, window_level, edge_level)
            expected = restore_size(restore_color(grid, seed_colors), window_size)
            assert np.array_equal(np.array(previews[window_level][edge_level]), np.array(expected))

    #윤곽이 실제로 그려지는 그림인지 확인 (윤곽이 없으면 단계끼리 결과가 같아 위 비교가 약해짐)
    assert not np.array_equal(np.array(previews[0][0]), np.array(previews[0][3]))

def test_apply_edge_does_not_modify_input():
    #미리보기는 window마다 median 결과 하나를 윤곽 단계 4개가 함께 씀 -> apply_edge가 원본을 바꾸면 다음 단계가 오염됨
    #윤곽 단계는 높을수록 앞 단계의 윤곽을 포함해서, 원본이 바뀌어도 위 비교 테스트로는 드러나지 않으므로 따로 확인
    img = make_photo_like(430, 320)
    img_arr = np.array(img)
    base_pixel = generate_pixel(img, WINDOW_LEVELS[0])
    before = base_pixel.copy()

    result = apply_edge(base_pixel, img_arr, WINDOW_LEVELS[0], *EDGE_LEVELS[3])
    assert np.array_equal(base_pixel, before)
    #윤곽이 실제로 그려졌는지도 확인 (안 그려졌다면 원본이 안 바뀐 게 당연함)
    assert not np.array_equal(result, before)
