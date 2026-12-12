#include "config.hpp"
#include "http_client.hpp"
#include "iot_device.hpp"
#include "telemetry.hpp"

#include <cassert>
#include <cmath>
#include <cstdio>
#include <iostream>
#include <string>
#include <vector>

using std::cout;
using std::endl;
using std::string;
using std::vector;

namespace
{
    const string kTestConfigPath = "/tmp/drift_bench_iot_test.cfg";

    void test_config_persistence_and_ble_commands ()
    {
        std::remove(kTestConfigPath.c_str());

        DeviceConfig cfg = make_default_config();
        string error_msg;
        assert(validate_config(cfg, &error_msg));

        string reply;
        assert(apply_ble_command("SET sampling_rate_hz=250", &cfg, &reply));
        assert(cfg.sampling_rate_hz == 250);
        assert(apply_ble_command("SET wifi_ssid=Lab-ESP32-5G", &cfg, &reply));
        assert(cfg.wifi_ssid == "Lab-ESP32-5G");
        assert(apply_ble_command("SET power_mode=light_sleep", &cfg, &reply));
        assert(cfg.power_mode == PowerMode::LIGHT_SLEEP);

        // Invalid parameters must be rejected without corrupting config
        assert(!apply_ble_command("SET sampling_rate_hz=5000", &cfg, &reply));
        assert(cfg.sampling_rate_hz == 250);
        assert(!apply_ble_command("SET server_url=ftp://invalid", &cfg, &reply));
        assert(!apply_ble_command("SET power_mode=turbo", &cfg, &reply));

        assert(save_config(kTestConfigPath, cfg));

        DeviceConfig loaded;
        assert(load_config(kTestConfigPath, &loaded));
        assert(loaded.sampling_rate_hz == 250);
        assert(loaded.wifi_ssid == "Lab-ESP32-5G");
        assert(loaded.power_mode == PowerMode::LIGHT_SLEEP);

        DeviceConfig reset_cfg;
        assert(reset_config_to_defaults(kTestConfigPath, &reset_cfg));
        assert(reset_cfg.sampling_rate_hz == 100);
        assert(reset_cfg.power_mode == PowerMode::ACTIVE);

        std::remove(kTestConfigPath.c_str());
        cout << "[Result] test_config_persistence_and_ble_commands PASSED" << endl;
    }

    void test_checksum_and_ring_buffer ()
    {
        ImuRingBuffer buffer(3);

        for (size_t i = 0; i < 5; ++i)
        {
            ImuSample sample;
            sample.timestamp_us = static_cast<int64_t>(i * 10000);
            sample.ax = 0.1 * static_cast<double>(i);
            sample.ay = 0.0;
            sample.az = 9.81;
            sample.gx = 0.0;
            sample.gy = 0.0;
            sample.gz = 0.0;
            sample.checksum = compute_sample_checksum(sample);
            sample.checksum_valid = verify_sample_checksum(sample);
            assert(sample.checksum_valid);
            buffer.push(sample);
        }

        // Capacity is 3, so oldest 2 samples (0, 10000) were overwritten
        assert(buffer.size() == 3);
        assert(buffer.dropped_count() == 2);

        vector<ImuSample> batch = buffer.pop_batch(2);
        assert(batch.size() == 2);
        assert(batch[0].timestamp_us == 20000);
        assert(batch[1].timestamp_us == 30000);
        assert(buffer.size() == 1);

        // Tampering with ax invalidates checksum
        ImuSample tampered = batch[0];
        tampered.ax += 1.5;
        assert(!verify_sample_checksum(tampered));

        cout << "[Result] test_checksum_and_ring_buffer PASSED" << endl;
    }

    void test_static_calibration_and_local_displacement ()
    {
        vector<ImuSample> calm_samples = simulate_stationary_samples(60, 100, 0.015, 0.002);
        CalibrationData cal = calculate_static_calibration(
            calm_samples.data(),
            calm_samples.size(),
            2000.0,
            0.05
        );

        assert(cal.valid);
        assert(std::fabs(cal.accel_bias_x - 0.015) < 0.002);
        assert(cal.accel_x_stddev < 0.01);

        // Excessive vibration must invalidate calibration
        vector<ImuSample> shaking_samples = simulate_stationary_samples(60, 100, 0.015, 0.50);
        CalibrationData noisy_cal = calculate_static_calibration(
            shaking_samples.data(),
            shaking_samples.size(),
            2000.0,
            0.05
        );
        assert(!noisy_cal.valid);

        // Local displacement check on simulated 1.0 m run with zero residual bias
        vector<ImuSample> run_imu;
        vector<EncoderEvent> run_enc;
        simulate_experiment_run(100, 1.0, 1.0, 2000.0, 0.0, true, &run_imu, &run_enc);

        double estimated_m = estimate_local_displacement_m(run_imu.data(), run_imu.size(), 0.0);
        assert(std::fabs(estimated_m - 1.0) < 0.05);
        assert(run_enc.front().event_type == "start_switch");
        assert(run_enc.back().event_type == "end_switch");
        assert(std::fabs(run_enc.back().position_m - 1.0) < 0.001);

        cout << "[Result] test_static_calibration_and_local_displacement PASSED" << endl;
    }

    void test_json_serialization_and_extractors ()
    {
        string login_json = build_login_json("user@driftbench.ua", "Secret123!");
        assert(login_json.find("\"email\":\"user@driftbench.ua\"") != string::npos);

        string token;
        assert(extract_json_string("{\"access_token\":\"abc.def.ghi\",\"token_type\":\"bearer\"}", "access_token", &token));
        assert(token == "abc.def.ghi");

        int session_id = 0;
        assert(extract_json_int("{\"id\":42,\"status\":\"completed\"}", "id", &session_id));
        assert(session_id == 42);

        double max_drift = 0.0;
        assert(extract_json_double("{\"max_drift_m\":0.03125,\"rms_error_m\":0.012}", "max_drift_m", &max_drift));
        assert(std::fabs(max_drift - 0.03125) < 1e-6);

        cout << "[Result] test_json_serialization_and_extractors PASSED" << endl;
    }

    void test_watchdog_and_device_reboot_lifecycle ()
    {
        std::remove(kTestConfigPath.c_str());

        WatchdogTimer wdt(1000);
        wdt.feed(100);
        assert(!wdt.is_expired(900));
        assert(wdt.is_expired(1200));

        IotDevice device(kTestConfigPath);
        assert(device.boot());

        string reply;
        assert(device.handle_ble_command("SET sampling_rate_hz=200", &reply));
        assert(device.run_static_calibration(false));
        assert(device.acquire_run_into_buffer(0.5, 0.5, true));
        assert(device.buffered_imu_count() > 0);

        // Reboot clears volatile buffers and calibration, but keeps persisted NVS settings
        assert(device.reboot());
        assert(device.reboot_count() == 1);
        assert(device.buffered_imu_count() == 0);
        assert(device.buffered_encoder_count() == 0);
        assert(!device.calibration().valid);
        assert(device.config().sampling_rate_hz == 200);

        // Factory reset restores defaults
        assert(device.factory_reset());
        assert(device.config().sampling_rate_hz == 100);

        std::remove(kTestConfigPath.c_str());
        cout << "[Result] test_watchdog_and_device_reboot_lifecycle PASSED" << endl;
    }
}

int main ()
{
    test_config_persistence_and_ble_commands();
    test_checksum_and_ring_buffer();
    test_static_calibration_and_local_displacement();
    test_json_serialization_and_extractors();
    test_watchdog_and_device_reboot_lifecycle();

    cout << "[Result] All 5 IoT client C++ unit tests passed" << endl;
    return 0;
}
