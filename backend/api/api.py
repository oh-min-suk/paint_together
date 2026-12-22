from fastapi import FastAPI
from contextlib import asynccontextmanager
import asyncio
from api.projects import router as project_router
from api.previews import router as image_router
from api.users import router as user_router
from api.ws import router as web_router
from api.ws import manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    #서버 시작 시
    save_routine = asyncio.create_task(manager.save_loop())
    yield 
    #서버 종료 시
    save_routine.cancel()
    try:
        await save_routine
    except asyncio.CancelledError:
        print("cancel success")
    finally:
        await manager.save_all()
        print("save success")

app = FastAPI(lifespan = lifespan)

@app.get("/")
def hello():
    return {"message": "hello"}

app.include_router(project_router)
app.include_router(image_router)
app.include_router(user_router)
app.include_router(web_router)