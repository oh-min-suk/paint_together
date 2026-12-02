from fastapi import FastAPI, HTTPException
from schemas.stock import StockResponse

app = FastAPI()
DB = {"005930":"삼성전자"}

@app.get("/")
def hello():
    return {"message": "hello"}

@app.get("/stocks/{ticker}", response_model = StockResponse)
def get_ticker(ticker: str, days: int = 30):
    if ticker not in DB:
        raise HTTPException(status_code = 404)
    return {"ticker": ticker, "name":DB[ticker].encode("UTF-8"), "days": days}