from contextlib import asynccontextmanager

from fastapi import FastAPI

from database import Base, engine
from routers import auth_logs, benches, calibrations, roles, sessions, telemetry, users


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Drift-Bench API",
    description="Backend API for inertial drift comparison with linear encoder reference marks.",
    version="1.0.0",
    lifespan=lifespan,
)

API_V1_PREFIX = "/api/v1"

app.include_router(roles.router, prefix=API_V1_PREFIX)
app.include_router(users.router, prefix=API_V1_PREFIX)
app.include_router(benches.router, prefix=API_V1_PREFIX)
app.include_router(calibrations.router, prefix=API_V1_PREFIX)
app.include_router(sessions.router, prefix=API_V1_PREFIX)
app.include_router(telemetry.router, prefix=API_V1_PREFIX)
app.include_router(auth_logs.router, prefix=API_V1_PREFIX)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok"}