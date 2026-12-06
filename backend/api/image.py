from fastapi import APIRouter, HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

router = APIRouter()

SIZE_LIMIT = 10 * 1024 * 1024 #MB
WIDTH_LIMIT = 5000
HEIGHT_LIMIT = 5000

@router.post("/image")
def get_file(file:UploadFile):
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

    return {"filename": file.filename,
            "content_type": img.format,
            "size": file.size}
    