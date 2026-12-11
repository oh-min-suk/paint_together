from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends
from sqlalchemy.orm import Session
from io import BytesIO
import base64

from image.convert import make_preview
from image.exception import ImageAreaError
from api.upload import check_file
from db.color_util import get_base_color
from db.session import get_db

router = APIRouter()

@router.post("/image")
def send_preview(file:UploadFile = File(),left:int = Form(), 
             upper:int = Form(), right:int = Form(), lower:int = Form(),
            session:Session = Depends(get_db)):
    
    #파일 크기 및 이미지 크기 검사
    img = check_file(file)
    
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
    