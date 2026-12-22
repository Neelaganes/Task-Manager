# Task Manager API

A RESTful Task Manager backend built with **FastAPI**, **SQLAlchemy 2.0**, and **PostgreSQL**. It supports user registration, JWT-based authentication, and full per-user task CRUD operations with strict ownership isolation.

---

## Technologies Used

| Layer | Technology |
| --- | --- |
| **Web Framework** | [FastAPI](https://fastapi.tiangolo.com/) (`fastapi[standard]`) |
| **ORM & Database** | [SQLAlchemy 2.0+](https://www.sqlalchemy.org/) with PostgreSQL (`psycopg2-binary`) |
| **Validation & Serialization** | Pydantic v2 (`email-validator` for `EmailStr`) |
| **Authentication** | JWT (`PyJWT`, `HS256`, 30-minute expiration) via OAuth2 Bearer |
| **Password Hashing** | Argon2 via [`pwdlib[argon2]`](https://github.com/frankie567/pwdlib) |
| **Configuration** | `python-dotenv` (`.env` environment variables) |
| **Form Parsing** | `python-multipart` (required for `OAuth2PasswordRequestForm`) |

---

## Project Structure

```text
Task-manager/
├── app/
│   ├── __init__.py          # (optional package marker)
│   ├── database.py          # Loads .env, creates SQLAlchemy engine, SessionLocal, Base
│   ├── models.py            # SQLAlchemy ORM models: User and Task
│   ├── schemas.py           # Pydantic v2 request/response schemas & validators
│   ├── security.py          # Argon2 password hashing & HS256 JWT creation
│   ├── dependencies.py      # get_db session dependency & get_current_user JWT guard
│   ├── main.py              # FastAPI app, table creation, router registration
│   └── routers/
│       ├── auth.py          # /auth/register and /auth/login endpoints
│       └── tasks.py         # /tasks CRUD endpoints with pagination
├── .env                     # Local secrets (DATABASE_URL, JWT_SECRET_KEY) - do not commit
├── requirements.txt         # Python dependencies
└── README.md
```

*(Note: `__init__.py` is not required for Python 3.3+ namespace packages.)*

---

## How It Works

```mermaid
flowchart LR
    Client["Client / Swagger UI"] --> Auth["/auth (register, login)"]
    Client --> Tasks["/tasks (CRUD)"]
    Auth --> Security["security.py (Argon2 + JWT)"]
    Tasks --> Deps["dependencies.py (get_current_user)"]
    Deps --> Security
    Auth --> DB["PostgreSQL via SQLAlchemy"]
    Tasks --> DB
    Deps --> DB
```

1. **Startup ([main.py](app/main.py))**:
   - Imports `models` so `User` and `Task` are registered on `Base.metadata`.
   - Calls `Base.metadata.create_all(bind=engine)` to create the `users` and `tasks` tables if they do not already exist.
   - Mounts the `auth` and `tasks` routers on the FastAPI app.

2. **Database Layer ([database.py](app/database.py), [models.py](app/models.py))**:
   - Reads `DATABASE_URL` from `.env` (raises `ValueError` if missing).
   - Creates a SQLAlchemy `engine`, `SessionLocal` (`autocommit=False, autoflush=False`), and `Base(DeclarativeBase)`.
   - Defines two related tables:
     - **`users`**: `id`, `email` (unique, indexed), `hashed_password`.
     - **`tasks`**: `id`, `title`, `description` (nullable), `completed` (default `False`), `created_at` (timezone-aware UTC timestamp), `user_id` (`ForeignKey("users.id")`).
   - Deleting a user cascades to their tasks (`cascade="all, delete-orphan"`).

3. **Request Lifecycle & Dependency Injection ([dependencies.py](app/dependencies.py))**:
   - `get_db()` opens a `SessionLocal` database session per request, yields it to the route handler, and closes it automatically in `finally`.
   - `get_current_user()` extracts the bearer token via `OAuth2PasswordBearer(tokenUrl="/auth/login")`, decodes it with `JWT_SECRET_KEY` and `HS256`, reads `sub` as the integer `User.id`, and loads the user from the database. Invalid/expired tokens or unknown users return `401 Unauthorized`.

4. **Authentication ([security.py](app/security.py), [routers/auth.py](app/routers/auth.py))**:
   - Passwords are never stored in plain text — they are hashed with Argon2 via `pwdlib`.
   - Login verifies the password and returns a signed HS256 JWT containing `sub: str(user.id)` and a UTC `exp` claim set to 30 minutes from issuance.

5. **Validation ([schemas.py](app/schemas.py))**:
   - Validates email format (`EmailStr`), password length (8–128, non-blank), task title length (1–200, trimmed and non-blank), and description length (max 2000).
   - Response schemas use `from_attributes=True` to serialize SQLAlchemy objects directly while excluding sensitive fields like `hashed_password`.

6. **Task Ownership & Pagination ([routers/tasks.py](app/routers/tasks.py))**:
   - Every `/tasks` endpoint requires a valid JWT and filters queries by `Task.user_id == current_user.id`.
   - Missing tasks or tasks owned by another user return `404 Not Found` via the shared `_get_user_task()` helper.
   - `GET /tasks` supports `skip` (default `0`, `>= 0`) and `limit` (default `10`, `1–100`), ordered newest first.

---

## Setup & Running Locally

### 1. Create and activate a virtual environment

```powershell
python -m venv venv
venv\Scripts\activate
```

### 2. Install dependencies

```powershell
pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file in the project root:

```env
DATABASE_URL=postgresql+psycopg2://USER:PASSWORD@localhost:5432/task_manager
JWT_SECRET_KEY=your-strong-random-secret-key
```

> Make sure your PostgreSQL database is running and reachable before starting the server.

### 4. Start the development server

```powershell
fastapi dev app\main.py
```

- API base URL: `http://127.0.0.1:8000`
- Interactive Swagger docs: `http://127.0.0.1:8000/docs`
- ReDoc docs: `http://127.0.0.1:8000/redoc`

---

## API Endpoints

### Health

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/` | No | Returns `{"message": "Task Manager API is running"}` |

### Auth (`/auth`)

| Method | Path | Auth | Status | Description |
| --- | --- | --- | --- | --- |
| `POST` | `/auth/register` | No | `201` / `409` | Register a new user (`email`, `password`). Email is normalized to lowercase. |
| `POST` | `/auth/login` | No | `200` / `401` | Login using `application/x-www-form-urlencoded` (`username` = email, `password`). Returns a Bearer JWT. |

#### Example: Register
```json
// POST /auth/register
{
  "email": "user@example.com",
  "password": "strongpassword123"
}
```
Response (`201 Created`):
```json
{
  "id": 1,
  "email": "user@example.com"
}
```

#### Example: Login
Send as form data (`username=user@example.com`, `password=strongpassword123`):
```json
{
  "access_token": "<jwt-token>",
  "token_type": "bearer"
}
```

### Tasks (`/tasks`)

All `/tasks` endpoints require the header:
```text
Authorization: Bearer <jwt-token>
```

| Method | Path | Query Params | Status | Description |
| --- | --- | --- | --- | --- |
| `POST` | `/tasks` | — | `201` | Create a new task for the authenticated user |
| `GET` | `/tasks` | `skip=0`, `limit=10` (1–100) | `200` | List the authenticated user's tasks (newest first) |
| `GET` | `/tasks/{task_id}` | — | `200` / `404` | Retrieve a single task by ID |
| `PATCH` | `/tasks/{task_id}` | — | `200` / `404` | Partially update `title`, `description`, or `completed` |
| `DELETE` | `/tasks/{task_id}` | — | `204` / `404` | Delete a task by ID |

#### Example: Create Task
```json
// POST /tasks
{
  "title": "Finish API docs",
  "description": "Write README with endpoint examples"
}
```

#### Example: Update Task
```json
// PATCH /tasks/1
{
  "completed": true
}
```

---

## Security Notes

- Keep `.env` out of version control (add `.env`, `venv/`, and `__pycache__/` to `.gitignore`).
- Passwords are hashed with Argon2 before storage and never returned in API responses.
- Duplicate registration checks both pre-insert and database `IntegrityError` to handle concurrent requests safely.
- Failed logins return a generic `"Invalid email or password"` message to avoid leaking whether an email is registered.
