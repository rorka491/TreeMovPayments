import os

YOOKASSA_URL = "https://api.yookassa.ru/v3/payments"
SHOP_ID = os.getenv("SHOP_ID")
SECRET_KEY = os.getenv("SECRET_KEY")
FRONTEND_URL = os.getenv("FRONTEND_URL", "https://tgstat.ru/channel/@stage_first/3638")
