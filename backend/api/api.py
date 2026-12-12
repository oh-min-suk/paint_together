from fastapi import FastAPI
from api.projects import router as project_router
from api.previews import router as image_router
from api.users import router as user_router
from api.ws import router as web_router

app = FastAPI()

@app.get("/")
def hello():
    return {"message": "hello"}

app.include_router(project_router)
app.include_router(image_router)
app.include_router(user_router)
app.include_router(web_router)