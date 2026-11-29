"""Локалізовані повідомлення про помилки REST API (українська та англійська мови)."""

from constants import DEFAULT_ERROR_LOCALE

ERROR_MESSAGES = {
    "en": {
        "database_error": "Database error",
        "auth_token_required": "Bearer access token required",
        "auth_token_invalid": "Invalid or expired access token",
        "auth_account_inactive": "Invalid or inactive account",
        "auth_signing_unconfigured": "Access-token signing is not configured",
        "auth_invalid_credentials": "Invalid email or password",
        "auth_insufficient_permissions": "Insufficient role permissions",
        "role_already_exists": "Role '{name}' already exists",
        "role_does_not_exist": "Role with id={id} does not exist",
        "role_not_found": "Role with id={id} not found",
        "role_cannot_delete": "Cannot delete role assigned to existing users",
        "user_does_not_exist": "User with id={id} does not exist",
        "user_not_found": "User with id={id} not found",
        "user_email_exists": "User with this email already exists",
        "user_email_in_use": "Email already in use by another user",
        "user_cannot_delete_last_sys_admin": "Cannot delete the last active system administrator",
        "bench_serial_exists": "Bench with this serial number already exists",
        "bench_serial_in_use": "Serial number already in use by another bench",
        "bench_cannot_delete": "Cannot delete bench with existing experiment sessions",
        "bench_does_not_exist": "Bench with id={id} does not exist",
        "bench_not_found": "Bench with id={id} not found",
        "calibration_not_found": "Calibration with id={id} not found",
        "calibration_does_not_exist": "Calibration with id={id} does not exist",
        "calibration_wrong_bench": "Calibration does not belong to the specified bench",
        "session_not_found": "Session with id={id} not found",
        "session_other_user_create": "Cannot create a session for another user",
        "session_other_user_assign": "Cannot assign a session to another user",
        "batch_empty_imu": "Batch payload must contain at least one IMU sample",
        "batch_empty_encoder": "Batch payload must contain at least one encoder event",
        "batch_too_large": "Batch exceeds the configured limit of {max_size} records",
        "drift_calibration_required": "A valid calibration is required to calculate drift",
        "drift_calculation_invalid": "The session does not contain enough valid synchronized IMU and encoder data",
        "imu_sample_not_found": "IMU sample with id={id} not found in session {session_id}",
        "encoder_event_not_found": "Encoder event with id={id} not found in session {session_id}",
        "drift_analysis_not_found": "Drift analysis for session {session_id} not found",
        "drift_analysis_exists": "Drift analysis already exists for session {session_id}",
        "backup_import_not_empty": "Backup import requires an empty database with only its bootstrap administrator",
        "backup_invalid": "Backup is invalid or conflicts with the target database",
        "invalid_timezone": "Unsupported timezone '{tz}'",
        "certificate_invalid": "Invalid X.509 PEM certificate",
        "certificate_not_found": "TLS certificate with id={id} not found",
        "certificate_already_exists": "TLS certificate with this name or fingerprint already exists",
    },
    "uk": {
        "database_error": "Помилка бази даних",
        "auth_token_required": "Потрібен токен доступу Bearer",
        "auth_token_invalid": "Недійсний або прострочений токен доступу",
        "auth_account_inactive": "Недійсний або неактивний обліковий запис",
        "auth_signing_unconfigured": "Підпис токенів доступу не налаштовано",
        "auth_invalid_credentials": "Невірна електронна адреса або пароль",
        "auth_insufficient_permissions": "Недостатньо прав ролі для виконання операції",
        "role_already_exists": "Роль «{name}» вже існує",
        "role_does_not_exist": "Роль з id={id} не існує",
        "role_not_found": "Роль з id={id} не знайдено",
        "role_cannot_delete": "Неможливо видалити роль, призначену наявним користувачам",
        "user_does_not_exist": "Користувач з id={id} не існує",
        "user_not_found": "Користувача з id={id} не знайдено",
        "user_email_exists": "Користувач із цією електронною адресою вже існує",
        "user_email_in_use": "Електронна адреса вже використовується іншим користувачем",
        "user_cannot_delete_last_sys_admin": "Неможливо видалити останнього активного системного адміністратора",
        "bench_serial_exists": "Стенд із цим серійним номером вже існує",
        "bench_serial_in_use": "Серійний номер вже використовується іншим стендом",
        "bench_cannot_delete": "Неможливо видалити стенд із наявними експериментальними сесіями",
        "bench_does_not_exist": "Стенд з id={id} не існує",
        "bench_not_found": "Стенд з id={id} не знайдено",
        "calibration_not_found": "Калібрування з id={id} не знайдено",
        "calibration_does_not_exist": "Калібрування з id={id} не існує",
        "calibration_wrong_bench": "Калібрування не належить зазначеному стенду",
        "session_not_found": "Сесію з id={id} не знайдено",
        "session_other_user_create": "Неможливо створити сесію від імені іншого користувача",
        "session_other_user_assign": "Неможливо призначити сесію іншому користувачу",
        "batch_empty_imu": "Пакет має містити принаймні один відлік IMU",
        "batch_empty_encoder": "Пакет має містити принаймні одну подію енкодера",
        "batch_too_large": "Пакет перевищує встановлений ліміт у {max_size} записів",
        "drift_calibration_required": "Для розрахунку дрейфу потрібне коректне калібрування",
        "drift_calculation_invalid": "У сесії недостатньо коректних синхронізованих даних IMU та енкодера",
        "imu_sample_not_found": "Відлік IMU з id={id} не знайдено в сесії {session_id}",
        "encoder_event_not_found": "Подію енкодера з id={id} не знайдено в сесії {session_id}",
        "drift_analysis_not_found": "Аналіз дрейфу для сесії {session_id} не знайдено",
        "drift_analysis_exists": "Аналіз дрейфу для сесії {session_id} вже існує",
        "backup_import_not_empty": "Для імпорту база має містити лише початкового системного адміністратора",
        "backup_invalid": "Резервна копія некоректна або містить конфлікти з цільовою базою",
        "invalid_timezone": "Непідтримуваний часовий пояс «{tz}»",
        "certificate_invalid": "Некоректний X.509 PEM-сертифікат",
        "certificate_not_found": "TLS-сертифікат з id={id} не знайдено",
        "certificate_already_exists": "TLS-сертифікат із такою назвою або відбитком вже існує",
    },
}


def resolve_locale(
    accept_language: str | None = None,
    fallback: str = DEFAULT_ERROR_LOCALE,
) -> str:
    """Визначає підтримувану локаль із заголовка Accept-Language."""
    if accept_language:
        for language in accept_language.split(","):
            candidate = language.split(";", maxsplit=1)[0].strip().lower()
            candidate = candidate.split("-", maxsplit=1)[0]
            if candidate in ERROR_MESSAGES:
                return candidate
    return fallback if fallback in ERROR_MESSAGES else DEFAULT_ERROR_LOCALE


def get_message(
    key: str, accept_language: str | None = None, **parameters: object
) -> str:
    """Повертає локалізоване повідомлення про помилку за заголовком Accept-Language."""
    locale = resolve_locale(accept_language, fallback=DEFAULT_ERROR_LOCALE)
    return ERROR_MESSAGES[locale][key].format(**parameters)
