from fastapi import FastAPI
from api.projects import router as project_router

app = FastAPI()


@app.get("/")
def hello():
    return {"message": "hello"}

app.include_router(project_router)