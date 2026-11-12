"""Маршрути REST API для управління випробувальними стендами."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import crud
import schemas
from database import get_db
from utils.messages import get_message

router = APIRouter(prefix="/benches", tags=["Benches"])


@router.get("", response_model=list[schemas.BenchRead])
def list_benches(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Повертає перелік зареєстрованих апаратних стендів."""
    return crud.get_benches(db, skip=skip, limit=limit)


@router.post("", response_model=schemas.BenchRead, status_code=status.HTTP_201_CREATED)
def create_bench(
    payload: schemas.BenchCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    """Реєструє новий стенд із перевіркою унікальності серійного номера."""
    if payload.registered_by is not None:
        owner = crud.get_user(db, payload.registered_by)
        if owner is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=get_message(
                    "user_does_not_exist",
                    request.headers.get("accept-language"),
                    id=payload.registered_by,
                ),
            )
    try:
        return crud.create_bench(db, payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message(
                "bench_serial_exists", request.headers.get("accept-language")
            ),
        )


@router.get("/{bench_id}", response_model=schemas.BenchRead)
def get_bench(bench_id: int, request: Request, db: Session = Depends(get_db)):
    """Повертає характеристики стенда за ідентифікатором."""
    bench = crud.get_bench(db, bench_id)
    if bench is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "bench_not_found",
                request.headers.get("accept-language"),
                id=bench_id,
            ),
        )
    return bench


@router.put("/{bench_id}", response_model=schemas.BenchRead)
def update_bench(
    bench_id: int,
    payload: schemas.BenchUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    """Оновлює інформацію про стенд та перевіряє існування пов'язаного користувача."""
    bench = crud.get_bench(db, bench_id)
    owner_exists = (
        True
        if payload.registered_by is None
        else crud.get_user(db, payload.registered_by) is not None
    )
    if bench is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "bench_not_found",
                request.headers.get("accept-language"),
                id=bench_id,
            ),
        )
    if not owner_exists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=get_message(
                "user_does_not_exist",
                request.headers.get("accept-language"),
                id=payload.registered_by,
            ),
        )
    try:
        return crud.update_bench(db, bench, payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message(
                "bench_serial_in_use", request.headers.get("accept-language")
            ),
        )


@router.delete("/{bench_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_bench(bench_id: int, request: Request, db: Session = Depends(get_db)):
    """Видаляє стенд; повертає 409 Conflict, якщо на ньому є збережені експерименти."""
    bench = crud.get_bench(db, bench_id)
    if bench is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "bench_not_found",
                request.headers.get("accept-language"),
                id=bench_id,
            ),
        )
    try:
        crud.delete_bench(db, bench)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message(
                "bench_cannot_delete", request.headers.get("accept-language")
            ),
        )