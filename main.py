from fastapi import FastAPI
from fastapi.responses import RedirectResponse, JSONResponse
from src.database import SessionLocal, engine
from src.models import Base
from dotenv import load_dotenv
from .src.constants import YOOKASSA_URL, SHOP_ID, SECRET_KEY, FRONTEND_URL
from src import api_router


Base.metadata.create_all(bind=engine)

app = FastAPI(title="Payment Microservice for TreeMov")
app.include_router(api_router)
