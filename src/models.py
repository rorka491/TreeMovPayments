from sqlalchemy import Column, Integer, String, Boolean, DateTime, Float
from src.database import Base
from datetime import datetime

class Client(Base):
    __tablename__ = "clients"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(String, unique=True, index=True)  # внешний ID (например, из основного сервиса)
    subscription_type = Column(String)
    is_active = Column(Boolean, default=False)
    payment_id = Column(String, nullable=True)
    amount = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)