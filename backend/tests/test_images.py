import pytest
from fastapi.testclient import TestClient
from api.api import app
from PIL import Image
from io import BytesIO

client = TestClient(app)

def make_image(size:int, width:int, height:int, format:str, color:str = "RGB") -> BytesIO:
    img = Image.new(color, (width, height))
    #MB단위
    buffer = BytesIO(b"\x00" * size * 1024 * 1024)
    img.save(buffer, format = format)
    buffer.seek(0)
    return buffer

def test_get_img_success():
    #정상 PNG, JPEG
    png = make_image(1, 10, 10, "PNG")
    jpeg = make_image(1, 10, 10, "JPEG")
    
    png_result = client.post("/image", files = {"file":("png_file", png.getvalue(), "PNG")})
    jpeg_result = client.post("/image", files = {"file":("jpeg_file", jpeg.getvalue(), "JPEG")})
    
    assert png_result.status_code == 200
    assert jpeg_result.status_code == 200

def test_get_img_fail():
    #fake
    fake = BytesIO(b"This is a text file.")
    fake_result = client.post("/image", files = {"file":("fake_file", fake.getvalue(), "PNG")})
    assert fake_result.status_code == 422
    
    #GIF
    gif = make_image(1, 10, 10, "GIF")
    gif_result = client.post("/image", files = {"file":("gif_file", gif.getvalue(), "GIF")})
    assert gif_result.status_code == 422
    
    #width, height 위반
    wide = make_image(1, 5001, 1, "PNG")
    high = make_image(1, 1, 5001, "PNG")
    wide_result = client.post("/image", files = {"file":("wide_file", wide.getvalue(), "PNG")})
    high_result = client.post("/image", files = {"file":("high_file", high.getvalue(), "PNG")})
    assert wide_result.status_code == 413
    assert high_result.status_code == 413

    #용량 위반
    large = make_image(11, 1, 1, "PNG")
    large_result = client.post("/image", files = {"file":("large_file", large.getvalue(), "PNG")})
    assert large_result.status_code == 413
    
    #압축 해제시 용량 위반
    bomb = make_image(1, 20000, 20000, "PNG", color = "L")
    bomb_result = client.post("/image", files = {"file":("bomb_file", bomb.getvalue(), "PNG")})
    assert bomb_result.status_code == 413