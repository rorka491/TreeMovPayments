import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    YOOKASSA_URL = "https://api.yookassa.ru/v3/payments"
    SHOP_ID = os.getenv("SHOP_ID")
    SECRET_KEY = os.getenv("SECRET_KEY")
    FRONTEND_URL = os.getenv("FRONTEND_URL", "https://example.com")
    MAIN_SERVICE_URL = os.getenv("MAIN_SERVICE_URL", "https://main-service.com")
    MAIN_SERVICE_API_KEY = os.getenv("MAIN_SERVICE_API_KEY", "test-key")
    
    SUBSCRIPTION_DURATIONS = {
        "monthly": 30,
        "yearly": 365
    }

settings = Settings()