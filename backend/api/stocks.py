from fastapi import APIRouter, HTTPException
from schemas.stock import StockResponse


DB = {"005930":"삼성전자"}
router = APIRouter()

@router.get("/stocks/{ticker}", response_model = StockResponse)
def get_ticker(ticker: str, days: int = 30):
    if ticker not in DB:
        raise HTTPException(status_code = 404, 
                            detail = f"{ticker} doesn't exist in DB")
    return {"ticker": ticker, "name":DB[ticker], "days": days}