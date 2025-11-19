from sqlalchemy import Column, String, Boolean, DateTime, Float
from src.database import Base
from datetime import datetime
import uuid

class Payment(Base):
    __tablename__ = "payments"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    client_id = Column(String, index=True)  # ID пользователя из основного сервиса
    payment_id = Column(String, unique=True)  # ID платежа от ЮKassa
    subscription_type = Column(String)  # monthly, yearly, etc.
    amount = Column(Float)
    status = Column(String, default="pending")  # pending, succeeded, canceled
    created_at = Column(DateTime, default=datetime.utcnow)
    paid_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)

class Subscription(Base):
    __tablename__ = "subscriptions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    client_id = Column(String, unique=True, index=True)
    subscription_type = Column(String)
    is_active = Column(Boolean, default=False)
    payment_id = Column(String)
    activated_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class Client(Base):
    __tablename__ = "clients"

    client_id = Column(String, primary_key=True, index=True)
    subscription_type = Column(String)
    is_active = Column(Boolean, default=False)
    amount = Column(Float, nullable=True)
    payment_id = Column(String, nullable=True)