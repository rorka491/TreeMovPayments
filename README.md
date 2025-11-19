# Микросервис оплаты для TreeMov

## Функции
- Создание платежа через YooKassa
- Приём webhook'ов об успешной оплате
- Проверка статуса подписки по client_id

## Запуск
1. Создать `.env` по образцу `.env.example`
2. Установить зависимости: `pip install -r requirements.txt`
3. Запустить: `python main.py`

## Интеграция
Основной сервис вызывает:
- `POST /api/create-payment` с заголовком `X-API-Key`
- `GET /api/client/{id}/status` — для проверки доступа