"""Маршрути REST API для управління випробувальними стендами."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

import crud
import schemas
from database import get_db

router = APIRouter(prefix="/benches", tags=["Benches"])


@router.get("", response_model=list[schemas.BenchRead])
def list_benches(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Повертає перелік зареєстрованих апаратних стендів."""
    try:
        return crud.get_benches(db, skip=skip, limit=limit)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch benches",
        )


@router.post("", response_model=schemas.BenchRead, status_code=status.HTTP_201_CREATED)
def create_bench(payload: schemas.BenchCreate, db: Session = Depends(get_db)):
    """Реєструє новий стенд із перевіркою унікальності серійного номера."""
    if payload.registered_by is not None:
        try:
            owner = crud.get_user(db, payload.registered_by)
        except SQLAlchemyError:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error while verifying user",
            )
        if owner is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User with id={payload.registered_by} does not exist",
            )
    try:
        return crud.create_bench(db, payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bench with this serial number already exists",
        )
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while creating bench",
        )


@router.get("/{bench_id}", response_model=schemas.BenchRead)
def get_bench(bench_id: int, db: Session = Depends(get_db)):
    """Повертає характеристики стенда за ідентифікатором."""
    try:
        bench = crud.get_bench(db, bench_id)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while fetching bench",
        )
    if bench is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bench with id={bench_id} not found",
        )
    return bench


@router.put("/{bench_id}", response_model=schemas.BenchRead)
def update_bench(
    bench_id: int, payload: schemas.BenchUpdate, db: Session = Depends(get_db)
):
    """Оновлює інформацію про стенд та перевіряє існування пов'язаного користувача."""
    try:
        bench = crud.get_bench(db, bench_id)
        owner_exists = (
            True
            if payload.registered_by is None
            else crud.get_user(db, payload.registered_by) is not None
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while validating bench update",
        )
    if bench is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bench with id={bench_id} not found",
        )
    if not owner_exists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User with id={payload.registered_by} does not exist",
        )
    try:
        return crud.update_bench(db, bench, payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Serial number already in use by another bench",
        )
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while updating bench",
        )


@router.delete("/{bench_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_bench(bench_id: int, db: Session = Depends(get_db)):
    """Видаляє стенд; повертає 409 Conflict, якщо на ньому є збережені експерименти."""
    try:
        bench = crud.get_bench(db, bench_id)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while fetching bench",
        )
    if bench is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bench with id={bench_id} not found",
        )
    try:
        crud.delete_bench(db, bench)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete bench with existing experiment sessions",
        )
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while deleting bench",
        )