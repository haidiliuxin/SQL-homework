# Pokemon Database Management System

A small Pokemon database management system with a Python HTTP backend, MySQL storage, and a browser-based frontend.

## Features

- User login and admin login
- Query-only permission for normal users
- Full create, update, delete, move management, and operation log access for admins
- Pokemon profile browsing with image, intro, types, abilities, stats, and learnable moves
- MySQL view-based profile query
- Trigger-guarded Pokemon insertion
- Stored-procedure move update
- Transactional Pokemon deletion

## Environment

- Python 3.10+
- MySQL 8.0+
- Browser

## Database

Default connection used by the backend:

```text
host: localhost
port: 3306
database: pokemon_db
user: root
password: 123456
```

You can override these values with environment variables:

```text
POKEMON_DB_HOST
POKEMON_DB_PORT
POKEMON_DB_USER
POKEMON_DB_PASSWORD
POKEMON_DB_NAME
```

Initialize the database:

```powershell
mysql -u root -p123456 < schema.sql
mysql -u root -p123456 pokemon_db < engineering_operations.sql
```

## Install

```powershell
python -m pip install -r backend/requirements.txt
```

## Run

```powershell
python backend/server.py
```

Open:

```text
http://localhost:8080/
```

## Accounts

| Role | Username | Password | Permission |
|---|---|---|---|
| User | user | user123 | Query only |
| Admin | admin | admin123 | Full management |

## Main Files

- `backend/server.py`: HTTP API and static frontend server
- `frontend_real/`: frontend application
- `schema.sql`: database schema and seed data
- `engineering_operations.sql`: triggers, stored procedures, view, and operation log
- `queries.sql`: example query statements
