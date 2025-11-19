from fastapi import FastAPI
from src.database import engine
from src.models import Base
from src.api import router as api_router

# Создаем таблицы
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Payment Microservice for TreeMov",
    description="Сервис обработки платежей и управления подписками",
    version="1.0.0"
)

app.include_router(api_router)

@app.get("/")
async def root():
    return {"message": "Payment microservice is running"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)


INTERNAL_API_KEY = os.getenv("INTERNAL_API_KEY")

@app.get("/api/client/{client_id}/status")
def get_client_status(client_id: str):
    db = SessionLocal()
    client = db.query(Client).filter(Client.client_id == client_id).first()
    db.close()
    if not client:
        return JSONResponse(status_code=404, content={"error": "Client not found"})
    return {
        "client_id": client.client_id,
        "is_active": client.is_active,
        "subscription_type": client.subscription_type
    }