# Smart Warehouse Fullstack Project

This folder combines the uploaded Backend + Frontend into one runnable project.

## Project structure

```text
merged_warehouse_project/
├── app/                  # FastAPI backend
│   ├── core/             # config, database, security
│   ├── models/           # SQLAlchemy database models
│   ├── schemas/          # Pydantic validation schemas
│   ├── routers/          # API endpoints
│   ├── services/         # S3 helper service
│   └── main.py           # app entry point + frontend serving
├── frontend/             # HTML/CSS/JS frontend
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## Run locally

```bash
cd merged_warehouse_project
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open the frontend:

```text
http://127.0.0.1:8000
```

Open API docs:

```text
http://127.0.0.1:8000/docs
```

## Demo login

```text
admin@warehouse.com / admin12345
manager@warehouse.com / manager12345
```

## What is connected

- Login and signup use `/api/auth`.
- Inventory table uses `/api/inventory`.
- Add/Edit/Delete inventory calls the backend database.
- Orders form uses `/api/orders` and completes the order to update stock.
- Dashboard numbers update from real backend data.

## Notes for discussion

- The backend is FastAPI.
- Data persistence is SQLite locally, and can be changed to MySQL/RDS by editing `DATABASE_URL` in `.env`.
- The project is ready for Docker and cloud deployment.
