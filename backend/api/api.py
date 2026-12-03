from fastapi import FastAPI, HTTPException
from api.stocks import router


app = FastAPI()

@app.get("/")
def hello():
    return {"message": "hello"}

app.include_router(router)