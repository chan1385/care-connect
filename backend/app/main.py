from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg.errors import InvalidTextRepresentation

from .config import get_settings
from .db import close_pool
from .routers import people, sessions


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    close_pool()


app = FastAPI(title="Support Mate API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(people.router)
app.include_router(sessions.router)


@app.exception_handler(InvalidTextRepresentation)
def bad_uuid(_: Request, __: InvalidTextRepresentation):
    # A malformed id is treated like one that doesn't exist.
    return JSONResponse({"detail": "Not found."}, status_code=404)


@app.get("/api/health")
def health():
    return {"ok": True}
