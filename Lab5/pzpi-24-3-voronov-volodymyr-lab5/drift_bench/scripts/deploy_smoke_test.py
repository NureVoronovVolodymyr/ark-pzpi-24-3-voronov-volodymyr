"""Наскрізна перевірка розгорнутої системи Drift-Bench (PostgreSQL + FastAPI + IoT-клієнт)."""

import os
import subprocess
import sys

import httpx

BASE_URL = os.getenv("DRIFT_API_URL", "http://127.0.0.1:8000").rstrip("/")
ADMIN_EMAIL = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "admin@driftbench.ua")
ADMIN_PASSWORD = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "SysAdminPass2026!")
RESEARCHER_EMAIL = os.getenv("RESEARCHER_EMAIL", "o.kovalenko@driftbench.ua")
RESEARCHER_PASSWORD = os.getenv("RESEARCHER_PASSWORD", "BenchResearch2025!")


def _generate_temp_pem(common_name: str, days: int) -> str:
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


def _login(client: httpx.Client, email: str, password: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/token",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, f"Login failed for {email}: {resp.status_code} {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}", "Accept-Language": "uk"}


def run_smoke_tests() -> None:
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        # 1. Перевірка стану API
        health = client.get("/health")
        assert health.status_code == 200 and health.json()["status"] == "ok"
        print("[OK] 1. /health -> 200 ok")

        # 2. Вхід дослідника й перевірка локалізованої відмови RBAC (403)
        researcher_headers = _login(client, RESEARCHER_EMAIL, RESEARCHER_PASSWORD)
        forbidden = client.get("/api/v1/admin/settings", headers=researcher_headers)
        assert forbidden.status_code == 403
        assert "Недостатньо прав" in forbidden.json()["detail"]
        print("[OK] 2. Researcher auth + localized RBAC 403 check")

        # 3. Перевірка сесії, створеної IoT-клієнтом у PostgreSQL, та i18n-протоколу дрейфу
        sessions_resp = client.get(
            "/api/v1/sessions",
            params={"sort_by": "title"},
            headers=researcher_headers,
        )
        assert sessions_resp.status_code == 200, (
            f"GET /api/v1/sessions failed: {sessions_resp.status_code} {sessions_resp.text}"
        )
        sessions = sessions_resp.json()
        iot_sessions = [s for s in sessions if "IoT ESP32" in s["title"]]
        assert iot_sessions, f"No IoT client session found in {sessions}"
        iot_session_id = min(iot_sessions, key=lambda s: s["id"])["id"]

        report_si = client.get(
            f"/api/v1/sessions/{iot_session_id}/drift-analysis/report",
            params={"units": "SI", "tz": "Europe/Kyiv"},
            headers=researcher_headers,
        )
        assert report_si.status_code == 200, (
            f"GET report (SI) failed: {report_si.status_code} {report_si.text}"
        )
        si_data = report_si.json()
        assert si_data["distance_unit"] == "m", f"Unexpected SI unit: {si_data}"
        assert si_data["imu_samples_total"] >= 101, (
            f"Expected at least 101 IMU samples in session #{iot_session_id}, got {si_data['imu_samples_total']}"
        )
        assert si_data["imu_samples_valid"] == si_data["imu_samples_total"] - 1, (
            f"Expected 1 corrupted sample filtered out in session #{iot_session_id}, "
            f"got {si_data['imu_samples_valid']}/{si_data['imu_samples_total']}"
        )

        report_us = client.get(
            f"/api/v1/sessions/{iot_session_id}/drift-analysis/report",
            params={"units": "US", "tz": "America/New_York"},
            headers={**researcher_headers, "Accept-Language": "en"},
        )
        assert report_us.status_code == 200, (
            f"GET report (US) failed: {report_us.status_code} {report_us.text}"
        )
        assert report_us.json()["distance_unit"] == "in", (
            f"Unexpected US unit: {report_us.json()}"
        )
        print(
            f"[OK] 3. IoT session #{iot_session_id} verified in PostgreSQL "
            f"(max_drift_m={si_data['max_drift_m']:.5f} m, valid={si_data['imu_samples_valid']}/{si_data['imu_samples_total']})"
        )

        # 4. GDPR-самообслуговування дослідника
        me_export = client.get("/api/v1/users/me/export", headers=researcher_headers)
        assert me_export.status_code == 200
        assert me_export.headers["cache-control"] == "no-store"
        assert me_export.json()["user"]["email"] == RESEARCHER_EMAIL
        print("[OK] 4. GDPR self-service profile export")

        # 5. Вхід системного адміністратора, налаштування та зведені показники
        admin_headers = _login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
        settings_patch = client.patch(
            "/api/v1/admin/settings",
            json={"default_sampling_rate_hz": 200, "max_telemetry_batch_size": 500},
            headers=admin_headers,
        )
        assert settings_patch.status_code == 200
        assert settings_patch.json()["default_sampling_rate_hz"] == 200

        # Повертаємо налаштування до базових
        client.patch(
            "/api/v1/admin/settings",
            json={"default_sampling_rate_hz": 100, "max_telemetry_batch_size": 1000},
            headers=admin_headers,
        )

        overview = client.get("/api/v1/admin/overview", headers=admin_headers)
        assert overview.status_code == 200
        ov = overview.json()
        assert ov["sessions_total"] >= 2 and ov["imu_samples_total"] >= 101
        print(
            f"[OK] 5. Admin settings & overview (users={ov['users_total']}, "
            f"sessions={ov['sessions_total']}, imu_samples={ov['imu_samples_total']})"
        )

        # 6. Керування TLS-сертифікатами
        pem = _generate_temp_pem("deploy-smoke.driftbench.local", days=20)
        cert_create = client.post(
            "/api/v1/admin/certificates",
            json={"name": "smoke-test-cert", "pem_certificate": pem},
            headers=admin_headers,
        )
        assert cert_create.status_code == 201
        cert_id = cert_create.json()["id"]
        assert cert_create.json()["status"] == "expiring_soon"
        cert_del = client.delete(
            f"/api/v1/admin/certificates/{cert_id}",
            headers=admin_headers,
        )
        assert cert_del.status_code == 204
        print("[OK] 6. TLS certificate X.509 register, status check, and delete")

        # 7. Резервне копіювання та захист від перезапису непорожньої БД (409)
        backup_resp = client.get("/api/v1/admin/backup", headers=admin_headers)
        assert backup_resp.status_code == 200
        backup_payload = backup_resp.json()
        assert len(backup_payload["sessions"]) >= 2
        restore_conflict = client.post(
            "/api/v1/admin/backup/restore",
            json=backup_payload,
            headers=admin_headers,
        )
        assert restore_conflict.status_code == 409
        print("[OK] 7. Backup export & non-empty restore 409 protection")

    print("[PASS] All 7 deployed system smoke checks succeeded!")


if __name__ == "__main__":
    try:
        run_smoke_tests()
    except Exception as exc:
        print(f"[FAIL] Smoke test failed: {exc}", file=sys.stderr)
        sys.exit(1)
