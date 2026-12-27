

\# Protected Orders API



REST API на FastAPI поверх PostgreSQL (`users`, `products`, `orders`) с JWT (OAuth2), проверкой прав владения, ролью `admin` и вычисляемым полем `total`.



\## Структура проекта



\- `app/main.py` — приложение FastAPI и маршруты

\- `app/database.py` — `engine`, `SessionLocal`, `Base`, зависимость `get\_db`

\- `app/models.py` — ORM-модели SQLAlchemy

\- `app/schemas.py` — схемы валидации и вывода Pydantic v2

\- `app/auth.py` — хеширование паролей, JWT, `get\_current\_user`, `require\_admin`

\- `scripts/demo.py` — демонстрационный сценарий на `httpx`

\- `tests/test\_orders\_api.py` — тесты на `pytest`

\- `.env.example` — шаблон переменных окружения



\## Установка и запуск (Windows / PowerShell)



```powershell

python -m venv .venv

.\\.venv\\Scripts\\Activate.ps1

pip install -r requirements.txt



Copy-Item .env.example .env

\# Заполните DATABASE\_URL и SECRET\_KEY в .env



Get-Content .env | ForEach-Object {

&#x20; if ($\_ -match '^\\s\*(\[^#]\[^=]+)=(.\*)$') {

&#x20;   \[Environment]::SetEnvironmentVariable($matches\[1].Trim(),$matches\[2].Trim(), "Process")

&#x20; }

}



fastapi dev app\\main.py

