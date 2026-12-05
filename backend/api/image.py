from fastapi import APIRouter, HTTPException, Depends, UploadFile, File

router = APIRouter()

@router.post("/image")
async def get_file(file:UploadFile):
    return {"filename": file.filename,
            "content_type": file.content_type,
            "size": file.size}