from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends
from PIL import Image, UnidentifiedImageError
from db.color_util import get_base_color
from db.session import get_db
from sqlalchemy.orm import Session
from image.convert import make_preview
from image.exception import ImageAreaError
from io import BytesIO
import base64

router = APIRouter()

SIZE_LIMIT = 10 * 1024 * 1024 #MB
WIDTH_LIMIT = 5000
HEIGHT_LIMIT = 5000

@router.post("/image")
def send_preview(file:UploadFile = File(),left:int = Form(), 
             upper:int = Form(), right:int = Form(), lower:int = Form(),
            session:Session = Depends(get_db)):
    #용량 큰 경우 제한
    if(file.size > SIZE_LIMIT):
        raise HTTPException(status_code = 413, detail = "too large file")
    try:
        img = Image.open(file.file)
    #이미지 파일 아닌 경우 제한
    except UnidentifiedImageError:
        raise HTTPException(status_code = 422, detail = "not an image file")
    #압축 해제 후 용량 큰 경우 제한
    except Image.DecompressionBombError:
        raise HTTPException(status_code = 413, detail = "too large file")
    #크기 제한
    if(img.width > WIDTH_LIMIT or img.height > HEIGHT_LIMIT):
        raise HTTPException(status_code = 413, detail = "too large file")
    #확장자 제한
    if(img.format not in ("PNG", "JPEG")):
        raise HTTPException(status_code = 422, detail = "PNG or JPEG only")

    
    #preview 이미지 생성
    base_color = get_base_color(session)
    area = (left, upper, right, lower)
    try:
        previews = make_preview(img, base_color, area)
    except ImageAreaError:
        raise HTTPException(status_code = 422, detail = "change the area")
    
    #이미지 문자열로 변환
    preview_list = []
    for win, imgs in previews.items():
        for edge, preview in imgs.items():
            #문자열 변환
            buffer = BytesIO()
            preview.save(buffer,format="PNG")
            png_bytes = buffer.getvalue()
            encoded = base64.b64encode(png_bytes)
            img_string = encoded.decode("utf-8")
            preview_list.append({"window_level":win, "edge_level":edge, "image":img_string})
    
    return {"previews": preview_list}
    