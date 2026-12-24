#pragma once

#include "config.hpp"
#include "http_client.hpp"
#include "telemetry.hpp"

#include <cstdint>
#include <string>
#include <vector>

using std::string;
using std::vector;

class WatchdogTimer
{
public:
    explicit WatchdogTimer (int timeout_ms);

    void set_timeout (int timeout_ms);

    void feed (int64_t now_ms);

    bool is_expired (int64_t now_ms) const;

    int timeout_ms () const;

private:
    int timeout_ms_;
    int64_t last_feed_ms_;
};

class IotDevice
{
public:
    explicit IotDevice (const string& config_path);

    bool boot ();

    bool reboot ();

    bool factory_reset ();

    bool handle_ble_command (const string& command, string* out_reply);

    bool set_power_mode (PowerMode mode);

    bool run_static_calibration (bool upload_to_server);

    bool acquire_run_into_buffer (double duration_sec, double target_distance_m, bool inject_corrupted_sample);

    bool flush_buffer_to_server (const string& session_title);

    void print_status () const;

    const DeviceConfig& config () const;

    const CalibrationData& calibration () const;

    size_t buffered_imu_count () const;

    size_t buffered_encoder_count () const;

    int last_session_id () const;

    int reboot_count () const;

private:
    bool ensure_authenticated (string* out_error);

    string config_path_;
    DeviceConfig config_;
    ImuRingBuffer imu_buffer_;
    vector<EncoderEvent> encoder_buffer_;
    CalibrationData calibration_;
    HttpClient http_client_;
    WatchdogTimer watchdog_;
    int last_calibration_id_;
    int last_session_id_;
    int reboot_count_;
    int64_t uptime_ms_;
};
