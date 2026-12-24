"""Парсинг X.509 PEM-сертифікатів і контроль строку їхньої дії."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import os
import ssl
import subprocess
import tempfile

import models

EXPIRING_SOON_DAYS = 30


class InvalidCertificateError(ValueError):
    """Виникає при передачі некоректного або непідтримуваного X.509 PEM-сертифіката."""


@dataclass(frozen=True)
class ParsedCertificate:
    """Метадані розібраного публічного X.509 сертифіката (без приватного ключа)."""

    subject: str
    issuer: str
    serial_number: str
    fingerprint_sha256: str
    not_before: datetime
    not_after: datetime


def _parse_openssl_date(raw_value: str) -> datetime:
    cleaned = " ".join(raw_value.strip().split())
    try:
        return datetime.strptime(cleaned, "%b %d %H:%M:%S %Y %Z").replace(
            tzinfo=timezone.utc
        )
    except ValueError as exc:
        raise InvalidCertificateError(f"Invalid certificate timestamp: {raw_value}") from exc


def _extract_with_openssl(pem_certificate: str) -> tuple[str, str, str, datetime, datetime]:
    completed = subprocess.run(
        [
            "openssl",
            "x509",
            "-noout",
            "-subject",
            "-issuer",
            "-serial",
            "-startdate",
            "-enddate",
        ],
        input=pem_certificate.encode("utf-8"),
        capture_output=True,
        check=False,
        timeout=5,
    )
    if completed.returncode != 0:
        raise InvalidCertificateError("Unable to decode X.509 certificate")

    fields: dict[str, str] = {}
    for line in completed.stdout.decode("utf-8", errors="replace").splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", maxsplit=1)
        fields[key.strip()] = value.strip()

    required = ("subject", "issuer", "serial", "notBefore", "notAfter")
    if any(key not in fields for key in required):
        raise InvalidCertificateError("Certificate is missing required X.509 fields")

    return (
        fields["subject"][:255],
        fields["issuer"][:255],
        fields["serial"][:128],
        _parse_openssl_date(fields["notBefore"]),
        _parse_openssl_date(fields["notAfter"]),
    )


def _format_ssl_name(rdns: tuple[tuple[tuple[str, str], ...], ...]) -> str:
    parts = [f"{key}={value}" for rdn in rdns for key, value in rdn]
    return ", ".join(parts)[:255] or "unknown"


def _extract_with_stdlib_fallback(
    pem_certificate: str,
) -> tuple[str, str, str, datetime, datetime]:
    decoder = getattr(ssl._ssl, "_test_decode_cert", None)  # type: ignore[attr-defined]
    if decoder is None:
        raise InvalidCertificateError("No X.509 decoder available")

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".pem", delete=False
        ) as temp_file:
            temp_file.write(pem_certificate)
            temp_path = temp_file.name
        info = decoder(temp_path)
    except Exception as exc:
        raise InvalidCertificateError("Unable to decode X.509 certificate") from exc
    finally:
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)

    return (
        _format_ssl_name(info.get("subject", ())),
        _format_ssl_name(info.get("issuer", ())),
        str(info.get("serialNumber", ""))[:128],
        _parse_openssl_date(info["notBefore"]),
        _parse_openssl_date(info["notAfter"]),
    )


def parse_pem_certificate(pem_certificate: str) -> ParsedCertificate:
    """Перевіряє PEM-сертифікат, обчислює SHA-256 відбиток і витягує поля X.509."""
    normalized = pem_certificate.strip()
    if "PRIVATE KEY" in normalized:
        raise InvalidCertificateError("Private keys must not be uploaded to certificate registry")

    try:
        der_bytes = ssl.PEM_cert_to_DER_cert(normalized)
    except ValueError as exc:
        raise InvalidCertificateError("Malformed PEM certificate") from exc

    fingerprint = hashlib.sha256(der_bytes).hexdigest()
    try:
        subject, issuer, serial_number, not_before, not_after = _extract_with_openssl(
            normalized
        )
    except FileNotFoundError:
        subject, issuer, serial_number, not_before, not_after = (
            _extract_with_stdlib_fallback(normalized)
        )

    return ParsedCertificate(
        subject=subject,
        issuer=issuer,
        serial_number=serial_number,
        fingerprint_sha256=fingerprint,
        not_before=not_before,
        not_after=not_after,
    )


def compute_certificate_status(
    certificate: models.TlsCertificate,
    now: datetime | None = None,
) -> tuple[str, int]:
    """Обчислює поточний стан сертифіката та кількість днів до завершення дії."""
    reference = now or datetime.now(timezone.utc)
    not_before = (
        certificate.not_before.replace(tzinfo=timezone.utc)
        if certificate.not_before.tzinfo is None
        else certificate.not_before.astimezone(timezone.utc)
    )
    not_after = (
        certificate.not_after.replace(tzinfo=timezone.utc)
        if certificate.not_after.tzinfo is None
        else certificate.not_after.astimezone(timezone.utc)
    )
    days_remaining = int((not_after - reference).total_seconds() // 86400)

    if not certificate.is_active:
        return "inactive", days_remaining
    if reference < not_before:
        return "not_yet_valid", days_remaining
    if reference >= not_after:
        return "expired", days_remaining
    if (not_after - reference) <= timedelta(days=EXPIRING_SOON_DAYS):
        return "expiring_soon", days_remaining
    return "active", days_remaining
