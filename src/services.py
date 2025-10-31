import httpx
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from typing import List, Optional
from .models import Subscription
from .schemas import SubscriptionStatus, WebhookNotification
from .config import settings

class NotificationService:
    async def notify_main_service(self, client_id: str, subscription_type: str, action: str):
        """Отправка уведомления основному сервису"""
        notification = WebhookNotification(
            client_id=client_id,
            subscription_type=subscription_type,
            action=action
        )
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{settings.MAIN_SERVICE_URL}/api/webhook/subscription",
                    json=notification.dict(),
                    headers={"Authorization": f"Bearer {settings.MAIN_SERVICE_API_KEY}"}
                )
                return response.status_code == 200
        except Exception as e:
            print(f"Failed to notify main service: {e}")
            return False

class SubscriptionService:
    def __init__(self, db: Session):
        self.db = db

    def get_subscription_status(self, client_id: str) -> SubscriptionStatus:
        subscription = self.db.query(Subscription).filter(Subscription.client_id == client_id).first()
        
        if not subscription or not subscription.is_active:
            return SubscriptionStatus(
                client_id=client_id,
                is_active=False,
                days_remaining=0
            )
        
        days_remaining = 0
        if subscription.expires_at:
            days_remaining = (subscription.expires_at - datetime.utcnow()).days
        
        return SubscriptionStatus(
            client_id=client_id,
            is_active=subscription.is_active,
            subscription_type=subscription.subscription_type,
            expires_at=subscription.expires_at,
            days_remaining=max(0, days_remaining)
        )

    def get_expired_subscriptions(self) -> List[Subscription]:
        """Получить список истекших подписок"""
        return self.db.query(Subscription).filter(
            Subscription.is_active == True,
            Subscription.expires_at < datetime.utcnow()
        ).all()

    def deactivate_subscription(self, client_id: str):
        """Деактивация подписки"""
        subscription = self.db.query(Subscription).filter(Subscription.client_id == client_id).first()
        if subscription:
            subscription.is_active = False
            self.db.commit()
            
            # Уведомляем основной сервис
            notification_service = NotificationService()
            notification_service.notify_main_service(
                client_id=client_id,
                subscription_type=subscription.subscription_type,
                action="deactivate"
            )