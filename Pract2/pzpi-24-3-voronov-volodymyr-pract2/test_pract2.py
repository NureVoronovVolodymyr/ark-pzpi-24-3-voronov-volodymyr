"""Автоматичні тести для перевірки трьох методів рефакторингу (Практичне заняття №2)."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest

import encapsulate_collection_after as enc_after
import encapsulate_collection_before as enc_before
import replace_constructor_with_factory_after as fac_after
import replace_constructor_with_factory_before as fac_before
import separate_query_from_modifier_after as sqm_after
import separate_query_from_modifier_before as sqm_before


def test_separate_query_from_modifier_removes_read_side_effects():
    # До рефакторингу: функція читання мовчки змінює БД і робить commit
    before_store = sqm_before.SettingsStore()
    rate_before = sqm_before.get_effective_sampling_rate(before_store)
    assert rate_before == 100
    assert before_store.commits == 1
    assert before_store.get(1) is not None

    # Після рефакторингу: читання не має побічних ефектів
    after_store = sqm_after.SettingsStore()
    assert sqm_after.find_system_settings(after_store) is None
    assert sqm_after.get_effective_sampling_rate(after_store) == 100
    assert after_store.commits == 0

    # Зміна стану відбувається лише через явний модифікатор
    updated = sqm_after.update_system_settings(
        after_store,
        sampling_rate_hz=200,
        max_batch_size=500,
        updated_by_user_id=1,
    )
    assert updated.default_sampling_rate_hz == 200
    assert sqm_after.get_effective_sampling_rate(after_store) == 200
    assert after_store.commits == 2


def test_encapsulate_collection_enforces_bench_invariants():
    # До рефакторингу: можна додати калібрування від іншого стенда без помилки
    before_bench = enc_before.Bench(id=1, serial_number="DB-01", name="Стенд 1")
    foreign_before = enc_before.Calibration(
        id=10, bench_id=99, accel_bias_x=0.01, encoder_ticks_per_meter=2000.0
    )
    enc_before.attach_calibrations_unchecked(before_bench, foreign_before)
    assert len(before_bench.calibrations) == 1
    assert before_bench.calibrations[0].bench_id == 99

    # Після рефакторингу: колекція повертається як tuple, мутація лише через методи
    after_bench = enc_after.Bench(id=1, serial_number="DB-01", name="Стенд 1")
    valid = enc_after.Calibration(
        id=1, bench_id=1, accel_bias_x=0.012, encoder_ticks_per_meter=2000.0
    )
    foreign = enc_after.Calibration(
        id=2, bench_id=99, accel_bias_x=0.01, encoder_ticks_per_meter=2000.0
    )
    bad_ticks = enc_after.Calibration(
        id=3, bench_id=1, accel_bias_x=0.01, encoder_ticks_per_meter=0.0
    )

    after_bench.add_calibration(valid)
    assert isinstance(after_bench.calibrations, tuple)
    assert after_bench.latest_calibration() == valid

    with pytest.raises(ValueError, match="не належить"):
        after_bench.add_calibration(foreign)
    with pytest.raises(ValueError, match="додатною"):
        after_bench.add_calibration(bad_ticks)
    with pytest.raises(ValueError, match="уже додане"):
        after_bench.add_calibration(valid)

    after_bench.remove_calibration(1)
    assert after_bench.calibrations == ()
    with pytest.raises(KeyError):
        after_bench.remove_calibration(1)


def test_replace_constructor_with_factory_protects_password_hashing():
    # До рефакторингу: конструктор не заважає випадково передати сирий пароль
    accidental_plain = fac_before.User(
        role_id=1,
        email="O.Kovalenko@DriftBench.ua",
        password_hash="PlainPassword123",
        full_name="Олександр Коваленко",
    )
    assert accidental_plain.password_hash == "PlainPassword123"

    # Після рефакторингу: create_with_password автоматично валідує й хешує пароль
    created = fac_after.User.create_with_password(
        role_id=1,
        email="  O.Kovalenko@DriftBench.ua ",
        raw_password="BenchResearch2025!",
        full_name=" Олександр Коваленко ",
    )
    assert created.email == "o.kovalenko@driftbench.ua"
    assert created.full_name == "Олександр Коваленко"
    assert created.password_hash.startswith("pbkdf2_sha256$")
    assert fac_after.verify_password("BenchResearch2025!", created.password_hash)

    with pytest.raises(ValueError, match="щонайменше 8"):
        fac_after.User.create_with_password(
            role_id=1,
            email="short@driftbench.ua",
            raw_password="123",
            full_name="Тест",
        )

    # Відновлення з резервної копії приймає лише валідний хеш
    restored = fac_after.User.from_backup(
        {
            "role_id": created.role_id,
            "email": created.email,
            "password_hash": created.password_hash,
            "full_name": created.full_name,
            "preferred_locale": created.preferred_locale,
            "preferred_units": created.preferred_units,
            "is_active": created.is_active,
            "created_at": created.created_at.isoformat(),
        }
    )
    assert restored.password_hash == created.password_hash

    with pytest.raises(ValueError, match="PBKDF2-HMAC-SHA256"):
        fac_after.User.from_backup(
            {
                "role_id": 1,
                "email": "bad@driftbench.ua",
                "password_hash": "PlainPassword123",
                "full_name": "Bad Backup",
                "created_at": created.created_at.isoformat(),
            }
        )
