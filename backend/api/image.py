from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends
from PIL import Image, UnidentifiedImageError
from db.color_util import get_base_color
from db.session import get_db
from sqlalchemy.orm import Session
from image.convert import make_preview
from image.exception import ImageAreaError

router = APIRouter()

SIZE_LIMIT = 10 * 1024 * 1024 #MB
WIDTH_LIMIT = 5000
HEIGHT_LIMIT = 5000

@router.post("/image")
def get_file(file:UploadFile = File(),left:int = Form(), 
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

    #COLOR TABLE 읽어오기
    base_color = get_base_color(session)
    area = (left, upper, right, lower)
    try:
        previews = make_preview(img, base_color, area)
    except ImageAreaError:
        raise HTTPException(status_code = 422, detail = "change the area")
    
    cnt = 0
    for key, value in previews.items():
        cnt += len(value)
    
    return {"filename": file.filename,
            "content_type": img.format,
            "size": file.size,
            "color num": len(base_color),
            "preview num": cnt}
    