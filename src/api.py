from typing import TYPE_CHECKING
from sqlalchemy.orm import Session
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi import APIRouter, Request, Depends
from .schemas import PaymentRequest
from .database import get_db
from .models import Client, Base
from .constants import YOOKASSA_URL, SHOP_ID, SECRET_KEY, FRONTEND_URL

router = APIRouter(prefix='/api')


@router.post("/create-payment")
async def create_payment(
    request: PaymentRequest,
    db: Session = Depends(get_db)
    ):

    client = db.query(Client).filter(Client.client_id == request.client_id).first()
    if not client:
        client = Client(
            client_id=request.client_id,
            subscription_type=request.subscription_type,
            is_active=False,
            amount=request.amount,
        )
        db.add(client)
        db.commit()
        db.refresh(client)

    payment_data = {
        "amount": {"value": f"{request.amount:.2f}", "currency": "RUB"},
        "confirmation": {"type": "redirect", "return_url": FRONTEND_URL},
        "capture": True,
        "description": f"Подписка {request.subscription_type}",
        "metadata": {"client_id": request.client_id},
    }

    idempotency_key = str(uuid.uuid4())

    async with httpx.AsyncClient() as client_http:
        try:
            response = await client_http.post(
                "https://api.yookassa.ru/v3/payments",
                json=payment_data,
                auth=(SHOP_ID, SECRET_KEY),
                headers={
                    "Idempotence-Key": idempotency_key,
                    "Content-Type": "application/json",
                },
            )

            print("YooKassa status:", response.status_code)
            print("YooKassa response:", response.text)

            if response.status_code != 200:
                raise HTTPException(
                    status_code=400, detail=f"YooKassa error: {response.text}"
                )

            payment_info = response.json()
            client.payment_id = payment_info["id"]
            db.commit()
            db.close()

            # Вместо RedirectResponse возвращаем JSON с URL
            return JSONResponse(
                {
                    "status": "success",
                    "payment_id": payment_info["id"],
                    "confirmation_url": payment_info["confirmation"][
                        "confirmation_url"
                    ],
                    "message": "Перейдите по ссылке для оплаты",
                }
            )

        except Exception as e:
            print("Exception during payment creation:", str(e))
            raise HTTPException(status_code=500, detail="Internal error")


@router.post("/webhook/yookassa")
async def yookassa_webhook(request: Request):
    payload = await request.json()
    event = payload.get("event")
    obj = payload.get("object", {})

    if event != "payment.succeeded":
        return {"status": "ignored"}

    payment_id = obj.get("id")
    metadata = obj.get("metadata", {})
    client_id = metadata.get("client_id")

    if not client_id or not payment_id:
        return {"error": "Missing client_id or payment_id"}, 400

    db = SessionLocal()
    client = db.query(Client).filter(Client.client_id == client_id).first()
    if client:
        client.is_active = True
        db.commit()
    db.close()

    return {"status": "OK"}


# Для тестирования: посмотреть всех клиентов
@router.get("/debug/clients")
def list_clients():
    db = SessionLocal()
    clients = db.query(Client).all()
    db.close()
    return [
        {"client_id": c.client_id, "active": c.is_active, "sub": c.subscription_type}
        for c in clients
    ]


@router.get("/")
async def root():
    return {"message": "Payment microservice is running"}


@router.get("/create-payment")
async def create_payment_get():
    return {"error": "Use POST method for this endpoint"}


@router.post("/debug/activate-client/{client_id}")
def manually_activate_client(client_id: str):
    db = SessionLocal()
    client = db.query(Client).filter(Client.client_id == client_id).first()

    if not client:
        return {"error": "Client not found"}

    client.is_active = True
    db.commit()
    db.close()

    return {"status": "activated", "client_id": client_id}
