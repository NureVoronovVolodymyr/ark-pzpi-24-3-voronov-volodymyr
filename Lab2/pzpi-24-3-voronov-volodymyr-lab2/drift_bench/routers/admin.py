"""Administrative settings and server activity endpoints."""

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

import crud
import models
import schemas
from constants import RoleName
from database import get_db
from utils.auth import get_current_user, require_roles

router = APIRouter(prefix="/admin", tags=["Administration"])
ADMIN_ROLES = (
    RoleName.BUSINESS_ADMIN,
    RoleName.SECURITY_ADMIN,
    RoleName.SYS_ADMIN,
)


@router.get(
    "/settings",
    response_model=schemas.SystemSettingsRead,
    dependencies=[Depends(require_roles(RoleName.SECURITY_ADMIN, RoleName.SYS_ADMIN))],
)
def get_system_settings(db: Session = Depends(get_db)) -> models.SystemSettings:
    return crud.get_system_settings(db)


@router.patch(
    "/settings",
    response_model=schemas.SystemSettingsRead,
    dependencies=[Depends(require_roles(RoleName.SECURITY_ADMIN, RoleName.SYS_ADMIN))],
)
def update_system_settings(
    payload: schemas.SystemSettingsUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> models.SystemSettings:
    settings = crud.get_system_settings(db)
    return crud.update_system_settings(
        db, settings, payload, updated_by_user_id=current_user.id
    )


@router.get(
    "/overview",
    response_model=schemas.AdminOverview,
    dependencies=[Depends(require_roles(*ADMIN_ROLES))],
)
def get_admin_overview(
    db: Session = Depends(get_db),
) -> schemas.AdminOverview:
    now = datetime.now(timezone.utc)
    last_day = now - timedelta(days=1)

    def count_rows(
        model: type[Any], *criteria: ColumnElement[bool]
    ) -> int:
        statement = select(func.count()).select_from(model)
        if criteria:
            statement = statement.where(*criteria)
        return int(db.scalar(statement) or 0)

    return schemas.AdminOverview(
        generated_at=now,
        users_total=count_rows(models.User),
        users_active=count_rows(models.User, models.User.is_active.is_(True)),
        benches_total=count_rows(models.Bench),
        sessions_total=count_rows(models.ExperimentSession),
        sessions_running=count_rows(
            models.ExperimentSession,
            models.ExperimentSession.status == "running",
        ),
        imu_samples_total=count_rows(models.ImuSample),
        encoder_events_total=count_rows(models.EncoderEvent),
        auth_events_last_24h=count_rows(
            models.AuthLog, models.AuthLog.created_at >= last_day
        ),
    )
