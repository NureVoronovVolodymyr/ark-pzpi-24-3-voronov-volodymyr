import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from database import initialize_database
from routers import (
    admin,
    auth,
    auth_logs,
    benches,
    calibrations,
    roles,
    sessions,
    telemetry,
    users,
)
from utils.messages import get_message

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_database()
    yield


app = FastAPI(
    title="Drift-Bench API",
    description="Backend API for inertial drift comparison with linear encoder reference marks.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(
    request: Request, _exception: SQLAlchemyError
) -> JSONResponse:
    logger.error(
        "Unhandled SQLAlchemy error",
        exc_info=(
            type(_exception),
            _exception,
            _exception.__traceback__,
        ),
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": get_message(
                "database_error", request.headers.get("accept-language")
            )
        },
    )


API_V1_PREFIX = "/api/v1"

app.include_router(roles.router, prefix=API_V1_PREFIX)
app.include_router(auth.router, prefix=API_V1_PREFIX)
app.include_router(users.router, prefix=API_V1_PREFIX)
app.include_router(benches.router, prefix=API_V1_PREFIX)
app.include_router(calibrations.router, prefix=API_V1_PREFIX)
app.include_router(sessions.router, prefix=API_V1_PREFIX)
app.include_router(telemetry.router, prefix=API_V1_PREFIX)
app.include_router(auth_logs.router, prefix=API_V1_PREFIX)
app.include_router(admin.router, prefix=API_V1_PREFIX)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok"}