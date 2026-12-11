from fastapi import FastAPI
from api.projects import router as project_router
from api.previews import router as image_router

app = FastAPI()


@app.get("/")
def hello():
    return {"message": "hello"}

app.include_router(project_router)
app.include_router(image_router)