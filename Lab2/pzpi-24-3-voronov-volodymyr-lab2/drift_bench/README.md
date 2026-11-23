# Drift-Bench API

REST API для керування стендами вимірювання дрейфу інерціальних датчиків та порівняння IMU-вимірювань із лінійним енкодером.

## Технології

- Python 3.11+
- FastAPI
- SQLAlchemy 2
- SQLite або PostgreSQL
- Pydantic
- Uvicorn
- pytest

## Структура проєкту

```text
drift_bench/
|-- main.py              # Створення FastAPI-додатка та реєстрація маршрутів
|-- database.py          # Підключення до БД і сесії SQLAlchemy
|-- models.py            # Моделі таблиць
|-- schemas.py           # Pydantic-схеми запитів і відповіді
|-- crud.py              # Операції з базою даних
|-- seed.py              # Початкові дані
|-- routers/             # REST-маршрути API
|-- services/            # Бізнес-логіка розрахунку дрейфу
|-- utils/               # Автентифікація, токени, локалізація та хешування паролів
|-- scripts/manage.py    # Допоміжні команди запуску
|-- tests/               # Інтеграційні та тестові перевірки
+-- docker-compose.yml   # PostgreSQL для локальної розробки
```

## Встановлення

Створіть і активуйте віртуальне середовище:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Для Windows активація середовища:

```powershell
.venv\Scripts\Activate.ps1
```

## База даних

За замовчуванням застосунок використовує локальний файл SQLite `drift_bench.db`.

Для PostgreSQL запустіть контейнер:

```bash
docker compose up -d
```

Після запуску PostgreSQL задайте змінну середовища перед стартом API:

```bash
export DATABASE_URL='postgresql+psycopg://drift_user:drift_password@localhost:5432/drift_bench'
```

Для Windows PowerShell:

```powershell
$env:DATABASE_URL='postgresql+psycopg://drift_user:drift_password@localhost:5432/drift_bench'
```

Таблиці створюються автоматично під час запуску FastAPI.

## Автентифікація та ролі

Для підпису access-токенів задайте `JWT_SECRET_KEY` довжиною щонайменше 32 символи.
Зберігайте ключ у змінних середовища або секрет-сховищі, не додавайте його до Git:

```bash
export JWT_SECRET_KEY="$(openssl rand -hex 32)"
```

Для PowerShell:

```powershell
$env:JWT_SECRET_KEY = "<випадковий секрет довжиною від 32 символів>"
```

Отримайте bearer-токен запитом `POST /api/v1/auth/token` з `email` і `password`,
після чого передавайте його в заголовку `Authorization: Bearer <token>`.
Токен діє 30 хвилин. Усі маршрути даних вимагають автентифікації; зміна ролей,
користувачів і налаштувань доступна адміністраторам безпеки та системи.
Керування стендами й калібруваннями доступне бізнес- та системним адміністраторам,
а дослідники можуть створювати сесії та передавати телеметрію.
Облікові записи `seed` призначені лише для локальної демонстрації; перед розгортанням
замініть їхні паролі та налаштуйте окремий секрет токенів.

## Запуск

Локальний сервер із автоматичним перезавантаженням:

```bash
python scripts/manage.py run
```

Або напряму:

```bash
uvicorn main:app --reload
```

API буде доступне за адресою:

- http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Перевірка стану: http://127.0.0.1:8000/health

## Початкові дані

Наповнити поточну базу демо-записами можна командою:

```bash
python scripts/manage.py seed
```

Скрипт створює ролі, користувачів, стенд, калібрування, сесію, телеметрію та результат аналізу дрейфу.

## Основні маршрути

Усі основні маршрути мають префікс `/api/v1`.

| Ресурс                 | Приклади маршрутів                      |
|------------------------|-----------------------------------------|
| Автентифікація         | `/auth/token`                           |
| Ролі                   | `/roles`                                |
| Користувачі            | `/users`                                |
| Стенди                 | `/benches`                              |
| Калібрування           | `/calibrations`                         |
| Експериментальні сесії | `/sessions`                             |
| Відліки IMU            | `/sessions/{session_id}/imu-samples`    |
| Події енкодера         | `/sessions/{session_id}/encoder-events` |
| Аналіз дрейфу          | `/sessions/{session_id}/drift-analysis` |
| Журнали автентифікації | `/auth-logs`                            |
| Адміністрування        | `/admin/settings`, `/admin/overview`   |

Пакетне завантаження IMU-відліків і подій енкодера доступне через кінцеві точки `/imu-samples/batch` і `/encoder-events/batch`.

API підтримує локалізовані помилки для української та англійської мов через заголовок `Accept-Language`.

Для автоматичного розрахунку метрик викличте
`POST /api/v1/sessions/{session_id}/drift-analysis/calculate`. Сервіс віднімає
зміщення осі X з калібрування, інтегрує прискорення трапецієподібним методом і
порівнює обчислену позицію з енкодером. Результат містить середню та максимальну
абсолютну похибку, RMS-похибку й пройдений енкодером шлях. Повторний виклик
оновлює результат для цієї сесії.

## Тестування

Запустити всі тести:

```bash
python scripts/manage.py test
```

Або напряму:

```bash
pytest -v
```

Тестовий режим автоматично використовує ізольовану in-memory SQLite-базу.

## Docker-команди

Запустити PostgreSQL:

```bash
python scripts/manage.py db-up
```

Зупинити PostgreSQL:

```bash
python scripts/manage.py db-down
```
