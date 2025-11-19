import os
import uuid
import json
from fastapi import FastAPI, Request, HTTPException, Header, Depends
from fastapi.responses import RedirectResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database import SessionLocal, Base, engine
from models import Client
import httpx
from dotenv import load_dotenv

load_dotenv()

Base.metadata.create_all(bind=engine)

app = FastAPI(title="TreeMov Payment Service")

YOOKASSA_URL = "https://api.yookassa.ru/v3/payments"
SHOP_ID = os.getenv("SHOP_ID")
SECRET_KEY = os.getenv("SECRET_KEY")
FRONTEND_URL = os.getenv("FRONTEND_URL")
INTERNAL_API_KEY = os.getenv("INTERNAL_API_KEY")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class PaymentRequest(BaseModel):
    client_id: str
    subscription_type: str
    amount: float

# 1. Создание платежа (только для внутреннего API)
@app.post("/api/create-payment")
async def create_payment(
    request: PaymentRequest,
    x_api_key: str = Header(..., alias="X-API-Key"),
    db: Session = Depends(get_db)
):
    if x_api_key != INTERNAL_API_KEY:
        raise HTTPException(status_code=403, detail="Forbidden")

    client = db.query(Client).filter(Client.client_id == request.client_id).first()
    if not client:
        client = Client(
            client_id=request.client_id,
            subscription_type=request.subscription_type,
            is_active=False,
            amount=request.amount
        )
        db.add(client)
    else:
        client.subscription_type = request.subscription_type
        client.amount = request.amount
        client.is_active = False  # сброс при новой оплате
    db.commit()
    db.refresh(client)

    payment_data = {
        "amount": {"value": f"{request.amount:.2f}", "currency": "RUB"},
        "confirmation": {"type": "redirect", "return_url": FRONTEND_URL},
        "capture": True,
        "description": f"Подписка {request.subscription_type} для {request.client_id}",
        "metadata": {"client_id": request.client_id}
    }

    idempotency_key = str(uuid.uuid4())

    async with httpx.AsyncClient() as client_http:
        response = await client_http.post(
            YOOKASSA_URL,
            json=payment_data,
            auth=(SHOP_ID, SECRET_KEY),
            headers={"Idempotency-Key": idempotency_key}
        )

        print("YooKassa status:", response.status_code)
        print("YooKassa response:", response.text)

        if response.status_code != 200:
            raise HTTPException(status_code=400, detail=f"YooKassa error: {response.text}")

        payment_info = response.json()
        client.payment_id = payment_info["id"]
        db.commit()

        return RedirectResponse(url=payment_info["confirmation"]["confirmation_url"])

# 2. Webhook от YooKassa
@app.post("/api/webhook/yookassa")
async def yookassa_webhook(request: Request, db: Session = Depends(get_db)):
    body = await request.body()
    payload = json.loads(body)

    if payload.get("event") != "payment.succeeded":
        return {"status": "ignored"}

    metadata = payload.get("object", {}).get("metadata", {})
    client_id = metadata.get("client_id")

    if not client_id:
        raise HTTPException(status_code=400, detail="Missing client_id")

    client = db.query(Client).filter(Client.client_id == client_id).first()
    if client:
        client.is_active = True
        db.commit()

    return {"status": "OK"}

# 3. Проверка статуса клиента (для основного сервиса)
@app.get("/api/client/{client_id}/status")
def get_client_status(client_id: str, db: Session = Depends(get_db)):
    client = db.query(Client).filter(Client.client_id == client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    return {
        "client_id": client.client_id,
        "is_active": client.is_active,
        "subscription_type": client.subscription_type
    }

# Запуск через python main.py
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)