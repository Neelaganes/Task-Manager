from fastapi import FastAPI

from app import models  # noqa: F401 - register models on Base.metadata
from app.database import Base, engine
from app.routers import auth, tasks

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Task Manager API")

app.include_router(auth.router)
app.include_router(tasks.router)


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "Task Manager API is running"}
