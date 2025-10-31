from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class PaymentRequest(BaseModel):
    client_id: str
    subscription_type: str
    amount: float

class PaymentResponse(BaseModel):
    status: str
    payment_id: str
    confirmation_url: str
    message: str

class WebhookNotification(BaseModel):
    client_id: str
    subscription_type: str
    action: str

class SubscriptionStatus(BaseModel):
    client_id: str
    is_active: bool
    subscription_type: Optional[str]
    expires_at: Optional[datetime]
    days_remaining: Optional[int]