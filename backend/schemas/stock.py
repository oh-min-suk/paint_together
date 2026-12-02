from pydantic import BaseModel

class StockResponse(BaseModel):
    ticker: str
    name: str
    days: int
    