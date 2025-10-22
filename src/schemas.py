from pydantic import BaseModel


class PaymentRequest(BaseModel):
    client_id: str
    subscription_type: str
    amount: float
