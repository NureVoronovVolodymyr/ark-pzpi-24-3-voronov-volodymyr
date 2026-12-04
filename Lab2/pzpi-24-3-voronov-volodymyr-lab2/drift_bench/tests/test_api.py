"""Автоматичні інтеграційні тести REST API та обмежень цілісності БД Drift-Bench."""

import subprocess
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import crud
from database import Base, create_db_engine, get_db
from main import app
import models
from utils.security import hash_password


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch):
    # StaticPool утримує єдине з'єднання для in-memory SQLite протягом тесту
    monkeypatch.setenv("JWT_SECRET_KEY", "test-signing-key-with-at-least-32-chars")
    test_engine = create_db_engine(
        "sqlite:///:memory:",
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=test_engine
    )
    Base.metadata.create_all(bind=test_engine)
    with TestingSessionLocal() as db:
        admin_role = models.Role(name="sys_admin", description="Test administrator")
        db.add(admin_role)
        db.flush()
        db.add(
            models.User(
                role_id=admin_role.id,
                email="test.admin@driftbench.ua",
                password_hash=hash_password("TestAdminPassword123"),
                full_name="Test Administrator",
            )
        )
        db.commit()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        token_response = test_client.post(
            "/api/v1/auth/token",
            json={
                "email": "test.admin@driftbench.ua",
                "password": "TestAdminPassword123",
            },
        )
        assert token_response.status_code == 200
        test_client.headers.update(
            {
                "Authorization": (
                    f"Bearer {token_response.json()['access_token']}"
                )
            }
        )
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def _create_base_fixtures(client: TestClient) -> dict[str, int]:
    role_resp = client.post(
        "/api/v1/roles",
        json={"name": "researcher", "description": "Лабораторний дослідник"},
    )
    assert role_resp.status_code == 201
    role_id = role_resp.json()["id"]

    user_resp = client.post(
        "/api/v1/users",
        json={
            "role_id": role_id,
            "email": "d.melnyk@driftbench.ua",
            "password": "StrongPassword123",
            "full_name": "Дмитро Мельник",
        },
    )
    assert user_resp.status_code == 201
    user_id = user_resp.json()["id"]

    bench_resp = client.post(
        "/api/v1/benches",
        json={
            "serial_number": "DB-ESP32-TEST-01",
            "name": "Тестовий стенд ESP32",
            "firmware_version": "1.0.0",
            "sampling_rate_hz": 200,
            "status": "active",
            "registered_by": user_id,
        },
    )
    assert bench_resp.status_code == 201
    bench_id = bench_resp.json()["id"]

    cal_resp = client.post(
        "/api/v1/calibrations",
        json={
            "bench_id": bench_id,
            "accel_bias_x": 0.01,
            "accel_bias_y": -0.02,
            "accel_bias_z": 0.005,
            "gyro_bias_x": 0.001,
            "gyro_bias_y": -0.001,
            "gyro_bias_z": 0.0002,
            "encoder_ticks_per_meter": 1800.0,
            "created_by": user_id,
        },
    )
    assert cal_resp.status_code == 201
    calibration_id = cal_resp.json()["id"]

    session_resp = client.post(
        "/api/v1/sessions",
        json={
            "bench_id": bench_id,
            "user_id": user_id,
            "calibration_id": calibration_id,
            "title": "Перевірка дрейфу на 1 м",
            "notes": "Рівномірний рух",
            "status": "running",
        },
    )
    assert session_resp.status_code == 201
    session_id = session_resp.json()["id"]

    return {
        "role_id": role_id,
        "user_id": user_id,
        "bench_id": bench_id,
        "calibration_id": calibration_id,
        "session_id": session_id,
    }


def test_sqlalchemy_errors_use_global_localized_handler(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(
        crud,
        "get_roles",
        Mock(side_effect=SQLAlchemyError("database details")),
    )
    response = client.get("/api/v1/roles", headers={"Accept-Language": "uk"})

    assert response.status_code == 500
    assert response.json() == {"detail": "Помилка бази даних"}


def test_roles_and_users_crud(client: TestClient):
    role_resp = client.post(
        "/api/v1/roles",
        json={"name": "security_admin", "description": "Адміністратор безпеки"},
    )
    assert role_resp.status_code == 201
    assert role_resp.json()["name"] == "security_admin"
    role_id = role_resp.json()["id"]

    duplicate_role = client.post("/api/v1/roles", json={"name": "sys_admin"})
    assert duplicate_role.status_code == 409
    localized_duplicate_role = client.post(
        "/api/v1/roles",
        json={"name": "sys_admin"},
        headers={"Accept-Language": "uk-UA,uk;q=0.9"},
    )
    assert localized_duplicate_role.status_code == 409
    assert localized_duplicate_role.json() == {"detail": "Роль «sys_admin» вже існує"}

    user_resp = client.post(
        "/api/v1/users",
        json={
            "role_id": role_id,
            "email": "i.savchenko@driftbench.ua",
            "password": "AdminPassword2025",
            "full_name": "Ірина Савченко",
        },
    )
    assert user_resp.status_code == 201
    user_data = user_resp.json()
    assert "password_hash" not in user_data
    assert user_data["preferred_locale"] == "uk"
    assert user_data["preferred_units"] == "SI"

    update_resp = client.put(
        f"/api/v1/users/{user_data['id']}",
        json={"full_name": "Ірина Савченко-Коваль", "is_active": False},
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["full_name"] == "Ірина Савченко-Коваль"
    assert update_resp.json()["is_active"] is False

    get_resp = client.get(f"/api/v1/users/{user_data['id']}")
    assert get_resp.status_code == 200


def test_roles_crud_and_restrict_delete(client: TestClient):
    role_resp = client.post(
        "/api/v1/roles",
        json={"name": "researcher", "description": "Початковий опис"},
    )
    assert role_resp.status_code == 201
    role_id = role_resp.json()["id"]

    get_resp = client.get(f"/api/v1/roles/{role_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["description"] == "Початковий опис"

    update_resp = client.put(
        f"/api/v1/roles/{role_id}",
        json={"description": "Оновлений опис"},
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["description"] == "Оновлений опис"
    invalid_name_update = client.put(
        f"/api/v1/roles/{role_id}",
        json={"name": None},
    )
    assert invalid_name_update.status_code == 422

    user_resp = client.post(
        "/api/v1/users",
        json={
            "role_id": role_id,
            "email": "role.owner@driftbench.ua",
            "password": "StrongPassword123",
            "full_name": "Власник ролі",
        },
    )
    assert user_resp.status_code == 201

    restricted_delete = client.delete(f"/api/v1/roles/{role_id}")
    assert restricted_delete.status_code == 409
    assert client.get(f"/api/v1/roles/{role_id}").status_code == 200

    other_role_resp = client.post(
        "/api/v1/roles",
        json={"name": "security_admin", "description": "Тимчасова роль"},
    )
    assert other_role_resp.status_code == 201
    other_role_id = other_role_resp.json()["id"]

    duplicate_name_update = client.put(
        f"/api/v1/roles/{role_id}",
        json={"name": "security_admin"},
    )
    assert duplicate_name_update.status_code == 409
    assert client.get(f"/api/v1/roles/{role_id}").json()["name"] == "researcher"

    delete_resp = client.delete(f"/api/v1/roles/{other_role_id}")
    assert delete_resp.status_code == 204
    assert client.get(f"/api/v1/roles/{other_role_id}").status_code == 404
    missing_role_update = client.put(
        f"/api/v1/roles/{other_role_id}",
        json={"description": "Не існує"},
    )
    assert missing_role_update.status_code == 404


def test_updates_reject_null_for_required_fields(client: TestClient):
    ids = _create_base_fixtures(client)

    user_response = client.put(
        f"/api/v1/users/{ids['user_id']}",
        json={"role_id": None},
    )
    assert user_response.status_code == 422

    bench_response = client.put(
        f"/api/v1/benches/{ids['bench_id']}",
        json={"sampling_rate_hz": None},
    )
    assert bench_response.status_code == 422

    calibration_response = client.put(
        f"/api/v1/calibrations/{ids['calibration_id']}",
        json={"accel_bias_x": None},
    )
    assert calibration_response.status_code == 422

    session_response = client.put(
        f"/api/v1/sessions/{ids['session_id']}",
        json={"title": None},
    )
    assert session_response.status_code == 422


def test_updates_allow_clearing_nullable_fields(client: TestClient):
    ids = _create_base_fixtures(client)

    bench_response = client.put(
        f"/api/v1/benches/{ids['bench_id']}",
        json={"registered_by": None},
    )
    assert bench_response.status_code == 200
    assert bench_response.json()["registered_by"] is None

    calibration_response = client.put(
        f"/api/v1/calibrations/{ids['calibration_id']}",
        json={"created_by": None},
    )
    assert calibration_response.status_code == 200
    assert calibration_response.json()["created_by"] is None

    session_response = client.put(
        f"/api/v1/sessions/{ids['session_id']}",
        json={"user_id": None, "calibration_id": None, "notes": None},
    )
    assert session_response.status_code == 200
    assert session_response.json()["user_id"] is None
    assert session_response.json()["calibration_id"] is None
    assert session_response.json()["notes"] is None


def test_telemetry_batch_and_drift_analysis(client: TestClient):
    ids = _create_base_fixtures(client)
    session_id = ids["session_id"]

    imu_batch = [
        {
            "timestamp_us": 10000,
            "ax": 0.12,
            "ay": -0.01,
            "az": 9.80,
            "gx": 0.001,
            "gy": 0.002,
            "gz": -0.001,
            "checksum_valid": True,
        },
        {
            "timestamp_us": 20000,
            "ax": 0.14,
            "ay": 0.00,
            "az": 9.81,
            "gx": 0.000,
            "gy": 0.001,
            "gz": 0.000,
            "checksum_valid": True,
        },
    ]
    batch_resp = client.post(
        f"/api/v1/sessions/{session_id}/imu-samples/batch", json=imu_batch
    )
    assert batch_resp.status_code == 201
    assert len(batch_resp.json()) == 2

    enc_batch = [
        {"timestamp_us": 0, "position_m": 0.0, "event_type": "start_switch"},
        {"timestamp_us": 20000, "position_m": 1.0, "event_type": "end_switch"},
    ]
    enc_resp = client.post(
        f"/api/v1/sessions/{session_id}/encoder-events/batch", json=enc_batch
    )
    assert enc_resp.status_code == 201
    assert len(enc_resp.json()) == 2

    drift_resp = client.post(
        f"/api/v1/sessions/{session_id}/drift-analysis",
        json={"max_drift_m": 0.035, "rms_error_m": 0.014, "total_distance_m": 1.0},
    )
    assert drift_resp.status_code == 201

    dup_drift = client.post(
        f"/api/v1/sessions/{session_id}/drift-analysis",
        json={"max_drift_m": 0.04, "rms_error_m": 0.02, "total_distance_m": 1.0},
    )
    assert dup_drift.status_code == 409

    get_drift = client.get(f"/api/v1/sessions/{session_id}/drift-analysis")
    assert get_drift.status_code == 200
    assert get_drift.json()["max_drift_m"] == 0.035

    del_drift = client.delete(f"/api/v1/sessions/{session_id}/drift-analysis")
    assert del_drift.status_code == 204
    assert client.get(f"/api/v1/sessions/{session_id}/drift-analysis").status_code == 404


def test_user_delete_anonymizes_audit_logs_and_preserves_telemetry(client: TestClient):
    ids = _create_base_fixtures(client)

    log_resp = client.post(
        "/api/v1/auth-logs",
        json={
            "user_id": ids["user_id"],
            "event_type": "login_success",
            "ip_address": "10.0.0.15",
        },
    )
    assert log_resp.status_code == 201
    log_id = log_resp.json()["id"]

    del_user = client.delete(f"/api/v1/users/{ids['user_id']}")
    assert del_user.status_code == 204

    session_resp = client.get(f"/api/v1/sessions/{ids['session_id']}")
    assert session_resp.status_code == 200
    assert session_resp.json()["user_id"] is None

    bench_resp = client.get(f"/api/v1/benches/{ids['bench_id']}")
    assert bench_resp.status_code == 200
    assert bench_resp.json()["registered_by"] is None

    cal_resp = client.get(f"/api/v1/calibrations/{ids['calibration_id']}")
    assert cal_resp.status_code == 200
    assert cal_resp.json()["created_by"] is None

    logs_resp = client.get("/api/v1/auth-logs")
    assert logs_resp.status_code == 200
    deleted_user_log = next(log for log in logs_resp.json() if log["id"] == log_id)
    assert deleted_user_log["user_id"] is None
    assert deleted_user_log["ip_address"] is None


def test_bench_delete_restricted_when_sessions_exist(client: TestClient):
    ids = _create_base_fixtures(client)

    del_bench = client.delete(f"/api/v1/benches/{ids['bench_id']}")
    assert del_bench.status_code == 409

    del_session = client.delete(f"/api/v1/sessions/{ids['session_id']}")
    assert del_session.status_code == 204

    del_bench_after = client.delete(f"/api/v1/benches/{ids['bench_id']}")
    assert del_bench_after.status_code == 204


def test_update_session_rejects_calibration_from_other_bench(client: TestClient):
    ids = _create_base_fixtures(client)

    other_bench_resp = client.post(
        "/api/v1/benches",
        json={
            "serial_number": "DB-ESP32-TEST-02",
            "name": "Другий стенд ESP32",
            "firmware_version": "1.1.0",
            "sampling_rate_hz": 100,
            "status": "active",
            "registered_by": ids["user_id"],
        },
    )
    assert other_bench_resp.status_code == 201
    other_bench_id = other_bench_resp.json()["id"]

    other_cal_resp = client.post(
        "/api/v1/calibrations",
        json={
            "bench_id": other_bench_id,
            "accel_bias_x": 0.02,
            "accel_bias_y": 0.01,
            "accel_bias_z": -0.01,
            "gyro_bias_x": 0.0,
            "gyro_bias_y": 0.0,
            "gyro_bias_z": 0.0,
            "encoder_ticks_per_meter": 2000.0,
            "created_by": ids["user_id"],
        },
    )
    assert other_cal_resp.status_code == 201
    other_cal_id = other_cal_resp.json()["id"]

    # Спроба прив'язати калібрування від іншого стенда до поточної сесії
    mismatch_cal_resp = client.put(
        f"/api/v1/sessions/{ids['session_id']}",
        json={"calibration_id": other_cal_id},
    )
    assert mismatch_cal_resp.status_code == 400

    # Спроба змінити стенд сесії, залишивши старе калібрування попереднього стенда
    mismatch_bench_resp = client.put(
        f"/api/v1/sessions/{ids['session_id']}",
        json={"bench_id": other_bench_id},
    )
    assert mismatch_bench_resp.status_code == 400


def test_validation_and_not_found_errors(client: TestClient):
    invalid_role = client.post("/api/v1/roles", json={"name": "unknown_role"})
    assert invalid_role.status_code == 422

    invalid_bench = client.post(
        "/api/v1/benches",
        json={
            "serial_number": "DB-ERR-01",
            "name": "Bad Rate Bench",
            "firmware_version": "1.0",
            "sampling_rate_hz": -50,
            "status": "active",
        },
    )
    assert invalid_bench.status_code == 422

    assert client.get("/api/v1/users/9999").status_code == 404
    assert client.get("/api/v1/sessions/9999/imu-samples").status_code == 404


def test_authentication_and_role_permissions(client: TestClient):
    unauthenticated = client.get(
        "/api/v1/users", headers={"Authorization": "Bearer invalid"}
    )
    assert unauthenticated.status_code == 401

    role_response = client.post(
        "/api/v1/roles",
        json={"name": "researcher", "description": "Research role"},
    )
    assert role_response.status_code == 201
    user_response = client.post(
        "/api/v1/users",
        json={
            "role_id": role_response.json()["id"],
            "email": "researcher@driftbench.ua",
            "password": "ResearchPassword123",
            "full_name": "Test Researcher",
        },
    )
    assert user_response.status_code == 201

    login_response = client.post(
        "/api/v1/auth/token",
        json={
            "email": "researcher@driftbench.ua",
            "password": "ResearchPassword123",
        },
    )
    assert login_response.status_code == 200
    researcher_headers = {
        "Authorization": f"Bearer {login_response.json()['access_token']}"
    }

    assert client.get("/api/v1/benches", headers=researcher_headers).status_code == 200
    assert (
        client.get("/api/v1/users", headers=researcher_headers).status_code == 403
    )
    assert (
        client.get("/api/v1/admin/backup", headers=researcher_headers).status_code
        == 403
    )


def test_admin_settings_apply_to_new_benches_and_batch_limit(client: TestClient):
    ids = _create_base_fixtures(client)
    settings_response = client.patch(
        "/api/v1/admin/settings",
        json={
            "default_sampling_rate_hz": 250,
            "max_telemetry_batch_size": 2,
        },
    )
    assert settings_response.status_code == 200

    bench_response = client.post(
        "/api/v1/benches",
        json={
            "serial_number": "DB-ESP32-SETTINGS-01",
            "name": "Bench with configured rate",
            "firmware_version": "1.0",
        },
    )
    assert bench_response.status_code == 201
    assert bench_response.json()["sampling_rate_hz"] == 250

    oversized_batch = client.post(
        f"/api/v1/sessions/{ids['session_id']}/imu-samples/batch",
        json=[
            {
                "timestamp_us": timestamp,
                "ax": 0.0,
                "ay": 0.0,
                "az": 0.0,
                "gx": 0.0,
                "gy": 0.0,
                "gz": 0.0,
            }
            for timestamp in (1, 2, 3)
        ],
    )
    assert oversized_batch.status_code == 422

    overview = client.get("/api/v1/admin/overview")
    assert overview.status_code == 200
    assert overview.json()["users_total"] == 2
    assert overview.json()["benches_total"] == 2
    assert overview.json()["sessions_total"] == 1


def test_admin_backup_export_and_bootstrap_only_restore(client: TestClient):
    exported = client.get("/api/v1/admin/backup")
    assert exported.status_code == 200
    assert "attachment" in exported.headers["content-disposition"]
    backup = exported.json()

    backup["roles"].append(
        {"id": 20, "name": "researcher", "description": "Imported researcher"}
    )
    backup["users"].append(
        {
            "id": 20,
            "role_id": 20,
            "email": "imported.researcher@driftbench.ua",
            "password_hash": "imported-password-hash",
            "full_name": "Imported Researcher",
            "preferred_locale": "uk",
            "preferred_units": "SI",
            "is_active": True,
            "created_at": "2026-01-01T00:00:00Z",
        }
    )
    backup["system_settings"] = {
        "default_sampling_rate_hz": 250,
        "max_telemetry_batch_size": 500,
        "updated_at": "2026-01-01T00:00:00Z",
        "updated_by_user_id": 20,
    }
    backup["benches"].append(
        {
            "id": 20,
            "serial_number": "DB-BACKUP-01",
            "name": "Imported bench",
            "firmware_version": "1.0",
            "sampling_rate_hz": 100,
            "status": "active",
            "registered_by": 20,
            "created_at": "2026-01-01T00:00:00Z",
        }
    )
    backup["calibrations"].append(
        {
            "id": 20,
            "bench_id": 20,
            "accel_bias_x": 0.01,
            "accel_bias_y": 0.0,
            "accel_bias_z": 0.0,
            "gyro_bias_x": 0.0,
            "gyro_bias_y": 0.0,
            "gyro_bias_z": 0.0,
            "encoder_ticks_per_meter": 1000.0,
            "created_by": 20,
            "calibrated_at": "2026-01-01T00:00:00Z",
        }
    )
    backup["sessions"].append(
        {
            "id": 20,
            "bench_id": 20,
            "user_id": 20,
            "calibration_id": 20,
            "title": "Imported session",
            "notes": None,
            "started_at": "2026-01-01T00:00:00Z",
            "ended_at": None,
            "status": "completed",
        }
    )
    backup["imu_samples"].append(
        {
            "id": 20,
            "session_id": 20,
            "timestamp_us": 0,
            "ax": 0.01,
            "ay": 0.0,
            "az": 0.0,
            "gx": 0.0,
            "gy": 0.0,
            "gz": 0.0,
            "checksum_valid": True,
        }
    )
    backup["encoder_events"].append(
        {
            "id": 20,
            "session_id": 20,
            "timestamp_us": 0,
            "position_m": 0.0,
            "event_type": "start_switch",
        }
    )
    backup["drift_analyses"].append(
        {
            "id": 20,
            "session_id": 20,
            "mean_abs_error_m": 0.0,
            "max_drift_m": 0.0,
            "rms_error_m": 0.0,
            "total_distance_m": 0.0,
            "calculated_at": "2026-01-01T00:00:00Z",
        }
    )

    restored = client.post("/api/v1/admin/backup/restore", json=backup)
    assert restored.status_code == 200, restored.json()
    assert restored.json()["benches_imported"] == 1
    assert restored.json()["sessions_imported"] == 1
    assert client.get("/api/v1/benches/20").status_code == 200
    assert client.get("/api/v1/sessions/20/drift-analysis").status_code == 200
    assert client.get("/api/v1/admin/settings").json()[
        "default_sampling_rate_hz"
    ] == 250


def test_admin_backup_restore_rejects_nonempty_target(client: TestClient):
    _create_base_fixtures(client)
    backup = client.get("/api/v1/admin/backup").json()

    response = client.post("/api/v1/admin/backup/restore", json=backup)

    assert response.status_code == 409


def test_admin_backup_restore_rejects_invalid_references(client: TestClient):
    backup = client.get("/api/v1/admin/backup").json()
    backup["imu_samples"].append(
        {
            "id": 99,
            "session_id": 999,
            "timestamp_us": 0,
            "ax": 0.0,
            "ay": 0.0,
            "az": 0.0,
            "gx": 0.0,
            "gy": 0.0,
            "gz": 0.0,
            "checksum_valid": True,
        }
    )

    response = client.post("/api/v1/admin/backup/restore", json=backup)

    assert response.status_code == 422
    assert client.get("/api/v1/benches").json() == []


def test_calculate_and_refresh_drift_analysis(client: TestClient):
    ids = _create_base_fixtures(client)
    session_id = ids["session_id"]

    imu_batch = [
        {
            "timestamp_us": 0,
            "ax": 0.01,
            "ay": 0.0,
            "az": 0.0,
            "gx": 0.0,
            "gy": 0.0,
            "gz": 0.0,
        },
        {
            "timestamp_us": 1_000_000,
            "ax": 0.01,
            "ay": 0.0,
            "az": 0.0,
            "gx": 0.0,
            "gy": 0.0,
            "gz": 0.0,
        },
    ]
    assert (
        client.post(
            f"/api/v1/sessions/{session_id}/imu-samples/batch", json=imu_batch
        ).status_code
        == 201
    )
    encoder_batch = [
        {"timestamp_us": 0, "position_m": 0.0, "event_type": "start_switch"},
        {"timestamp_us": 1_000_000, "position_m": 0.5, "event_type": "end_switch"},
    ]
    assert (
        client.post(
            f"/api/v1/sessions/{session_id}/encoder-events/batch",
            json=encoder_batch,
        ).status_code
        == 201
    )

    calculated = client.post(
        f"/api/v1/sessions/{session_id}/drift-analysis/calculate"
    )
    assert calculated.status_code == 201
    result = calculated.json()
    assert result["mean_abs_error_m"] == pytest.approx(0.25)
    assert result["max_drift_m"] == pytest.approx(0.5)
    assert result["rms_error_m"] == pytest.approx((0.5 / 2**0.5))
    assert result["total_distance_m"] == pytest.approx(0.5)

    refreshed = client.post(
        f"/api/v1/sessions/{session_id}/drift-analysis/calculate"
    )
    assert refreshed.status_code == 200
    assert refreshed.json()["id"] == result["id"]


def test_drift_calculation_requires_synchronized_data(client: TestClient):
    ids = _create_base_fixtures(client)

    response = client.post(
        f"/api/v1/sessions/{ids['session_id']}/drift-analysis/calculate"
    )

    assert response.status_code == 422


def _generate_self_signed_pem(common_name: str, days: int) -> str:
    completed = subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-keyout",
            "/dev/null",
            "-nodes",
            "-days",
            str(days),
            "-subj",
            f"/CN={common_name}/O=DriftBench",
        ],
        capture_output=True,
        check=True,
        timeout=10,
    )
    return completed.stdout.decode("utf-8")


def test_localized_auth_and_rbac_errors(client: TestClient):
    bad_login = client.post(
        "/api/v1/auth/token",
        json={
            "email": "test.admin@driftbench.ua",
            "password": "WrongPassword123",
        },
        headers={"Accept-Language": "uk"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json() == {"detail": "Невірна електронна адреса або пароль"}

    missing_token = client.get(
        "/api/v1/users",
        headers={"Authorization": "", "Accept-Language": "uk-UA,uk;q=0.9"},
    )
    assert missing_token.status_code == 401
    assert missing_token.json() == {"detail": "Потрібен токен доступу Bearer"}

    role_resp = client.post(
        "/api/v1/roles", json={"name": "researcher", "description": "Researcher"}
    )
    assert role_resp.status_code == 201
    user_resp = client.post(
        "/api/v1/users",
        json={
            "role_id": role_resp.json()["id"],
            "email": "uk.researcher@driftbench.ua",
            "password": "StrongPassword123",
            "full_name": "Олег Кравченко",
        },
    )
    assert user_resp.status_code == 201
    token_resp = client.post(
        "/api/v1/auth/token",
        json={
            "email": "uk.researcher@driftbench.ua",
            "password": "StrongPassword123",
        },
    )
    assert token_resp.status_code == 200
    researcher_headers = {
        "Authorization": f"Bearer {token_resp.json()['access_token']}",
        "Accept-Language": "uk",
    }

    forbidden = client.get("/api/v1/users", headers=researcher_headers)
    assert forbidden.status_code == 403
    assert forbidden.json() == {
        "detail": "Недостатньо прав ролі для виконання операції"
    }


def test_drift_report_supports_i18n_units_and_timezones(client: TestClient):
    ids = _create_base_fixtures(client)
    session_id = ids["session_id"]

    imu_batch = [
        {
            "timestamp_us": 0,
            "ax": 0.01,
            "ay": 0.0,
            "az": 0.0,
            "gx": 0.0,
            "gy": 0.0,
            "gz": 0.0,
        },
        {
            "timestamp_us": 1_000_000,
            "ax": 0.01,
            "ay": 0.0,
            "az": 0.0,
            "gx": 0.0,
            "gy": 0.0,
            "gz": 0.0,
        },
        {
            "timestamp_us": 2_000_000,
            "ax": 0.01,
            "ay": 0.0,
            "az": 0.0,
            "gx": 0.0,
            "gy": 0.0,
            "gz": 0.0,
            "checksum_valid": False,
        },
    ]
    encoder_batch = [
        {"timestamp_us": 0, "position_m": 0.0, "event_type": "start_switch"},
        {"timestamp_us": 1_000_000, "position_m": 1.0, "event_type": "end_switch"},
    ]
    assert (
        client.post(
            f"/api/v1/sessions/{session_id}/imu-samples/batch", json=imu_batch
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/v1/sessions/{session_id}/encoder-events/batch",
            json=encoder_batch,
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/v1/sessions/{session_id}/drift-analysis/calculate"
        ).status_code
        == 201
    )

    imperial_report = client.get(
        f"/api/v1/sessions/{session_id}/drift-analysis/report",
        params={"units": "IMPERIAL", "tz": "Europe/Kyiv"},
        headers={"Accept-Language": "uk"},
    )
    assert imperial_report.status_code == 200
    imperial_data = imperial_report.json()
    assert imperial_data["locale"] == "uk"
    assert imperial_data["text_direction"] == "ltr"
    assert imperial_data["unit_system"] == "IMPERIAL"
    assert imperial_data["distance_unit"] == "ft"
    assert imperial_data["timezone"] == "Europe/Kyiv"
    assert imperial_data["imu_samples_total"] == 3
    assert imperial_data["imu_samples_valid"] == 2
    assert imperial_data["encoder_events_total"] == 2
    assert imperial_data["total_distance_m"] == pytest.approx(1.0)
    assert imperial_data["total_distance"] == pytest.approx(3.280839895)
    assert "." in imperial_data["calculated_at_formatted"]

    us_report = client.get(
        f"/api/v1/sessions/{session_id}/drift-analysis/report",
        params={"units": "US", "tz": "America/New_York"},
        headers={"Accept-Language": "en"},
    )
    assert us_report.status_code == 200
    us_data = us_report.json()
    assert us_data["locale"] == "en"
    assert us_data["unit_system"] == "US"
    assert us_data["distance_unit"] == "in"
    assert us_data["total_distance"] == pytest.approx(39.37007874)
    assert "-" in us_data["calculated_at_formatted"]

    bad_tz = client.get(
        f"/api/v1/sessions/{session_id}/drift-analysis/report",
        params={"tz": "Mars/Olympus"},
        headers={"Accept-Language": "uk"},
    )
    assert bad_tz.status_code == 422
    assert "Mars/Olympus" in bad_tz.json()["detail"]


def test_ukrainian_locale_aware_sorting_for_benches_and_sessions(client: TestClient):
    ids = _create_base_fixtures(client)
    bench_names = [
        ("DB-SORT-1", "Їжак стенд"),
        ("DB-SORT-2", "Ґрунт стенд"),
        ("DB-SORT-3", "Горизонт стенд"),
        ("DB-SORT-4", "Єдність стенд"),
        ("DB-SORT-5", "Інерція стенд"),
        ("DB-SORT-6", "Еталон стенд"),
    ]
    for serial, name in bench_names:
        resp = client.post(
            "/api/v1/benches",
            json={
                "serial_number": serial,
                "name": name,
                "firmware_version": "1.0.0",
            },
        )
        assert resp.status_code == 201

    sorted_benches = client.get(
        "/api/v1/benches",
        params={"sort_by": "name"},
        headers={"Accept-Language": "uk"},
    )
    assert sorted_benches.status_code == 200
    names = [item["name"] for item in sorted_benches.json()]
    # Перевіряємо український алфавітний порядок: Г < Ґ < Е < Є < І < Ї < Т
    assert names == [
        "Горизонт стенд",
        "Ґрунт стенд",
        "Еталон стенд",
        "Єдність стенд",
        "Інерція стенд",
        "Їжак стенд",
        "Тестовий стенд ESP32",
    ]

    for title in ("Їзда 1", "Ґрадуювання", "Гіроскоп"):
        resp = client.post(
            "/api/v1/sessions",
            json={"bench_id": ids["bench_id"], "title": title},
        )
        assert resp.status_code == 201

    sorted_sessions = client.get(
        "/api/v1/sessions",
        params={"sort_by": "title"},
        headers={"Accept-Language": "uk"},
    )
    assert sorted_sessions.status_code == 200
    titles = [item["title"] for item in sorted_sessions.json()]
    assert titles == [
        "Гіроскоп",
        "Ґрадуювання",
        "Їзда 1",
        "Перевірка дрейфу на 1 м",
    ]


def test_gdpr_self_service_export_and_account_erasure(client: TestClient):
    ids = _create_base_fixtures(client)
    login_resp = client.post(
        "/api/v1/auth/token",
        json={
            "email": "d.melnyk@driftbench.ua",
            "password": "StrongPassword123",
        },
    )
    assert login_resp.status_code == 200
    user_headers = {
        "Authorization": f"Bearer {login_resp.json()['access_token']}"
    }

    profile_resp = client.get("/api/v1/users/me", headers=user_headers)
    assert profile_resp.status_code == 200
    assert profile_resp.json()["email"] == "d.melnyk@driftbench.ua"
    assert "password_hash" not in profile_resp.json()

    export_resp = client.get("/api/v1/users/me/export", headers=user_headers)
    assert export_resp.status_code == 200
    assert export_resp.headers["cache-control"] == "no-store"
    exported = export_resp.json()
    assert exported["user"]["id"] == ids["user_id"]
    assert len(exported["sessions"]) == 1
    assert any(
        log["event_type"] == "gdpr_data_export" for log in exported["auth_logs"]
    )

    # Останній активний sys_admin не може видалити сам себе
    blocked_admin_delete = client.delete(
        "/api/v1/users/me", headers={"Accept-Language": "uk"}
    )
    assert blocked_admin_delete.status_code == 409

    # Звичайний дослідник може видалити свій обліковий запис
    erasure_resp = client.delete("/api/v1/users/me", headers=user_headers)
    assert erasure_resp.status_code == 204
    assert client.get("/api/v1/users/me", headers=user_headers).status_code == 401

    # Телеметрія та сесія зберігаються без персонального зв'язку
    session_after = client.get(f"/api/v1/sessions/{ids['session_id']}")
    assert session_after.status_code == 200
    assert session_after.json()["user_id"] is None


def test_tls_certificate_administration_and_backup_roundtrip(client: TestClient):
    long_pem = _generate_self_signed_pem("api.driftbench.local", days=365)
    expiring_pem = _generate_self_signed_pem("iot.driftbench.local", days=10)

    create_active = client.post(
        "/api/v1/admin/certificates",
        json={"name": "server-primary", "pem_certificate": long_pem},
    )
    assert create_active.status_code == 201
    active_cert = create_active.json()
    assert active_cert["status"] == "active"
    assert active_cert["days_remaining"] >= 360
    assert len(active_cert["fingerprint_sha256"]) == 64

    create_expiring = client.post(
        "/api/v1/admin/certificates",
        json={"name": "iot-gateway", "pem_certificate": expiring_pem},
    )
    assert create_expiring.status_code == 201
    expiring_cert = create_expiring.json()
    assert expiring_cert["status"] == "expiring_soon"

    duplicate = client.post(
        "/api/v1/admin/certificates",
        json={"name": "server-primary-copy", "pem_certificate": long_pem},
    )
    assert duplicate.status_code == 409

    invalid_pem = client.post(
        "/api/v1/admin/certificates",
        json={
            "name": "broken-cert",
            "pem_certificate": "-----BEGIN CERTIFICATE-----\nINVALID\n-----END CERTIFICATE-----"
            + " " * 20,
        },
        headers={"Accept-Language": "uk"},
    )
    assert invalid_pem.status_code == 422
    assert invalid_pem.json() == {"detail": "Некоректний X.509 PEM-сертифікат"}

    overview = client.get("/api/v1/admin/overview")
    assert overview.status_code == 200
    assert overview.json()["certificates_total"] == 2
    assert overview.json()["certificates_expiring_soon"] == 1

    deactivate = client.patch(
        f"/api/v1/admin/certificates/{expiring_cert['id']}",
        json={"is_active": False},
    )
    assert deactivate.status_code == 200
    assert deactivate.json()["status"] == "inactive"

    backup = client.get("/api/v1/admin/backup").json()
    assert len(backup["tls_certificates"]) == 2

    delete_first = client.delete(f"/api/v1/admin/certificates/{active_cert['id']}")
    delete_second = client.delete(
        f"/api/v1/admin/certificates/{expiring_cert['id']}"
    )
    assert delete_first.status_code == 204
    assert delete_second.status_code == 204
    assert client.get("/api/v1/admin/certificates").json() == []

    restored = client.post("/api/v1/admin/backup/restore", json=backup)
    assert restored.status_code == 200
    assert restored.json()["tls_certificates_imported"] == 2
    assert len(client.get("/api/v1/admin/certificates").json()) == 2
