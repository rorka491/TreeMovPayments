import uuid
import httpx
from datetime import datetime, timedelta
from fastapi import APIRouter, Request, Depends, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from .schemas import PaymentRequest, PaymentResponse
from .database import get_db
from .models import Payment, Subscription
from .config import settings

router = APIRouter(prefix='/api')

@router.post("/create-payment", response_model=PaymentResponse)
async def create_payment(
    request: PaymentRequest,
    db: Session = Depends(get_db)
):
    # Рассчитываем срок действия подписки
    duration_days = settings.SUBSCRIPTION_DURATIONS.get(request.subscription_type, 30)
    expires_at = datetime.utcnow() + timedelta(days=duration_days)

    # Создаем запись о платеже
    payment = Payment(
        client_id=request.client_id,
        subscription_type=request.subscription_type,
        amount=request.amount,
        expires_at=expires_at
    )
    db.add(payment)
    db.commit()

    # Данные для ЮKassa
    payment_data = {
        "amount": {"value": f"{request.amount:.2f}", "currency": "RUB"},
        "confirmation": {"type": "redirect", "return_url": settings.FRONTEND_URL},
        "capture": True,
        "description": f"Подписка {request.subscription_type}",
        "metadata": {
            "client_id": request.client_id,
            "payment_db_id": payment.id,
            "subscription_type": request.subscription_type
        },
    }

    idempotency_key = str(uuid.uuid4())

    try:
        async with httpx.AsyncClient() as client_http:
            response = await client_http.post(
                settings.YOOKASSA_URL,
                json=payment_data,
                auth=(settings.SHOP_ID, settings.SECRET_KEY),
                headers={
                    "Idempotence-Key": idempotency_key,
                    "Content-Type": "application/json",
                },
            )

            print("YooKassa status:", response.status_code)
            print("YooKassa response:", response.text)

            if response.status_code != 200:
                payment.status = "failed"
                db.commit()
                raise HTTPException(
                    status_code=400, detail=f"YooKassa error: {response.text}"
                )

            payment_info = response.json()
            payment.payment_id = payment_info["id"]
            db.commit()

            return PaymentResponse(
                status="success",
                payment_id=payment_info["id"],
                confirmation_url=payment_info["confirmation"]["confirmation_url"],
                message="Перейдите по ссылке для оплаты"
            )

    except Exception as e:
        payment.status = "failed"
        db.commit()
        raise HTTPException(status_code=500, detail="Internal error")

@router.post("/webhook/yookassa")
async def yookassa_webhook(
    request: Request, 
    db: Session = Depends(get_db)
):
    payload = await request.json()
    event = payload.get("event")
    obj = payload.get("object", {})
    
    if event == "payment.succeeded":
        return await handle_successful_payment(obj, db)
    
    return {"status": "ignored"}

async def handle_successful_payment(payment_obj: dict, db: Session):
    metadata = payment_obj.get("metadata", {})
    client_id = metadata.get("client_id")
    payment_db_id = metadata.get("payment_db_id")
    subscription_type = metadata.get("subscription_type")

    if not all([client_id, payment_db_id, subscription_type]):
        return {"error": "Missing required metadata"}, 400

    # Обновляем статус платежа
    payment = db.query(Payment).filter(Payment.id == payment_db_id).first()
    if payment:
        payment.status = "succeeded"
        payment.paid_at = datetime.utcnow()
        db.commit()

        # Активируем подписку
        subscription = db.query(Subscription).filter(Subscription.client_id == client_id).first()
        if not subscription:
            subscription = Subscription(
                client_id=client_id,
                subscription_type=subscription_type,
                payment_id=payment.payment_id,
                activated_at=datetime.utcnow(),
                expires_at=payment.expires_at,
                is_active=True
            )
            db.add(subscription)
        else:
            subscription.subscription_type = subscription_type
            subscription.payment_id = payment.payment_id
            subscription.activated_at = datetime.utcnow()
            subscription.expires_at = payment.expires_at
            subscription.is_active = True
        
        db.commit()

    return {"status": "OK"}

# Тестовые эндпоинты
@router.get("/debug/payments")
def list_payments(db: Session = Depends(get_db)):
    payments = db.query(Payment).all()
    return [
        {
            "id": p.id,
            "client_id": p.client_id,
            "status": p.status,
            "amount": p.amount,
            "created_at": p.created_at
        }
        for p in payments
    ]

@router.get("/debug/subscriptions")
def list_subscriptions(db: Session = Depends(get_db)):
    subscriptions = db.query(Subscription).all()
    return [
        {
            "client_id": s.client_id,
            "is_active": s.is_active,
            "subscription_type": s.subscription_type,
            "expires_at": s.expires_at
        }
        for s in subscriptions
    ]

@router.post("/test/simulate-payment")
async def simulate_payment(
    client_id: str,
    db: Session = Depends(get_db)
):
    """Эмуляция успешного платежа для тестирования"""
    
    try:
        # Находим последний pending платеж для этого клиента
        payment = db.query(Payment).filter(
            Payment.client_id == client_id,
            Payment.status == "pending"
        ).order_by(Payment.created_at.desc()).first()
        
        print(f"Found payment: {payment}")  # Для отладки
        
        if not payment:
            return {"error": "No pending payment found for this client"}
        
        # Обновляем существующий платеж
        payment.status = "succeeded"
        payment.paid_at = datetime.utcnow()
        payment.payment_id = f"test_payment_{client_id}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        
        # Создаем или обновляем подписку
        subscription = db.query(Subscription).filter(Subscription.client_id == client_id).first()
        if not subscription:
            subscription = Subscription(
                client_id=client_id,
                subscription_type=payment.subscription_type,
                payment_id=payment.payment_id,
                is_active=True,
                activated_at=datetime.utcnow(),
                expires_at=payment.expires_at
            )
            db.add(subscription)
        else:
            subscription.subscription_type = payment.subscription_type
            subscription.payment_id = payment.payment_id
            subscription.activated_at = datetime.utcnow()
            subscription.expires_at = payment.expires_at
            subscription.is_active = True
        
        db.commit()
        
        return {
            "status": "subscription_activated", 
            "client_id": client_id,
            "payment_id": payment.id,
            "amount": payment.amount,
            "subscription_type": payment.subscription_type
        }
        
    except Exception as e:
        print(f"Error in simulate_payment: {str(e)}")  # Для отладки
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")