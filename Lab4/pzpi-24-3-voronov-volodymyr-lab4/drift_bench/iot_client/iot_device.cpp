#include "iot_device.hpp"

#include <iomanip>
#include <iostream>

using std::cout;
using std::endl;
using std::string;
using std::vector;

namespace
{
    const double kMaxCalibrationStddev = 0.05;
    const double kSimulatedBiasX = 0.014;
    const double kSimulatedNoiseAmp = 0.002;
}

WatchdogTimer::WatchdogTimer (int timeout_ms)
    : timeout_ms_(timeout_ms),
      last_feed_ms_(0)
{
}

void WatchdogTimer::set_timeout (int timeout_ms)
{
    timeout_ms_ = timeout_ms;
}

void WatchdogTimer::feed (int64_t now_ms)
{
    last_feed_ms_ = now_ms;
}

bool WatchdogTimer::is_expired (int64_t now_ms) const
{
    return (now_ms - last_feed_ms_) > static_cast<int64_t>(timeout_ms_);
}

int WatchdogTimer::timeout_ms () const
{
    return timeout_ms_;
}

IotDevice::IotDevice (const string& config_path)
    : config_path_(config_path),
      config_(make_default_config()),
      imu_buffer_(config_.ring_buffer_capacity),
      encoder_buffer_(),
      calibration_(),
      http_client_(config_.server_url),
      watchdog_(config_.watchdog_timeout_ms),
      last_calibration_id_(0),
      last_session_id_(0),
      reboot_count_(0),
      uptime_ms_(0)
{
    calibration_.valid = false;
    calibration_.accel_bias_x = 0.0;
    calibration_.accel_bias_y = 0.0;
    calibration_.accel_bias_z = 0.0;
    calibration_.gyro_bias_x = 0.0;
    calibration_.gyro_bias_y = 0.0;
    calibration_.gyro_bias_z = 0.0;
    calibration_.encoder_ticks_per_meter = config_.encoder_ticks_per_meter;
    calibration_.accel_x_stddev = 0.0;
}

bool IotDevice::boot ()
{
    DeviceConfig loaded;

    if (load_config(config_path_, &loaded))
    {
        config_ = loaded;
        cout << "[Init] Loaded NVS config from " << config_path_ << endl;
    }
    else
    {
        config_ = make_default_config();
        save_config(config_path_, config_);
        cout << "[Init] Created default NVS config at " << config_path_ << endl;
    }

    imu_buffer_ = ImuRingBuffer(config_.ring_buffer_capacity);
    encoder_buffer_.clear();
    http_client_.set_base_url(config_.server_url);
    http_client_.clear_bearer_token();
    watchdog_.set_timeout(config_.watchdog_timeout_ms);
    uptime_ms_ = 0;
    watchdog_.feed(uptime_ms_);

    cout << "[Init] ESP32 Drift-Bench IoT client ready (" << config_.serial_number << ")" << endl;
    return true;
}

bool IotDevice::reboot ()
{
    cout << "[Power] Rebooting device and clearing volatile telemetry buffers..." << endl;
    imu_buffer_.clear();
    encoder_buffer_.clear();
    http_client_.clear_bearer_token();
    calibration_.valid = false;
    last_calibration_id_ = 0;
    ++reboot_count_;

    return boot();
}

bool IotDevice::factory_reset ()
{
    cout << "[Config] Restoring factory default settings..." << endl;

    if (!reset_config_to_defaults(config_path_, &config_))
    {
        cout << "[Failure] Could not save factory defaults to " << config_path_ << endl;
        return false;
    }

    return reboot();
}

bool IotDevice::handle_ble_command (const string& command, string* out_reply)
{
    if (command == "REBOOT")
    {
        bool ok = reboot();

        if (out_reply != nullptr)
        {
            *out_reply = ok ? "Device rebooted" : "Reboot failed";
        }

        return ok;
    }

    if (command == "RESET")
    {
        bool ok = factory_reset();

        if (out_reply != nullptr)
        {
            *out_reply = ok ? "Factory defaults restored and saved" : "Factory reset failed";
        }

        return ok;
    }

    string reply;

    if (!apply_ble_command(command, &config_, &reply))
    {
        if (out_reply != nullptr)
        {
            *out_reply = reply;
        }

        return false;
    }

    if (!save_config(config_path_, config_))
    {
        if (out_reply != nullptr)
        {
            *out_reply = "Failed to persist configuration to NVS file";
        }

        return false;
    }

    http_client_.set_base_url(config_.server_url);
    watchdog_.set_timeout(config_.watchdog_timeout_ms);

    if (out_reply != nullptr)
    {
        *out_reply = reply;
    }

    return true;
}

bool IotDevice::set_power_mode (PowerMode mode)
{
    config_.power_mode = mode;

    if (!save_config(config_path_, config_))
    {
        return false;
    }

    cout << "[Power] Switched mode to " << power_mode_to_string(mode) << endl;
    return true;
}

bool IotDevice::ensure_authenticated (string* out_error)
{
    if (http_client_.has_bearer_token())
    {
        return true;
    }

    cout << "[HTTP] Authenticating as " << config_.api_email << " on " << config_.server_url << endl;
    return http_client_.authenticate(config_.api_email, config_.api_password, out_error);
}

bool IotDevice::run_static_calibration (bool upload_to_server)
{
    set_power_mode(PowerMode::ACTIVE);
    vector<ImuSample> samples = simulate_stationary_samples(
        config_.calibration_samples,
        config_.sampling_rate_hz,
        kSimulatedBiasX,
        kSimulatedNoiseAmp
    );

    calibration_ = calculate_static_calibration(
        samples.data(),
        samples.size(),
        config_.encoder_ticks_per_meter,
        kMaxCalibrationStddev
    );

    uptime_ms_ += 500;
    watchdog_.feed(uptime_ms_);

    if (!calibration_.valid)
    {
        cout << "[Failure] Bench moved during calibration (stddev=" << calibration_.accel_x_stddev << ")" << endl;
        return false;
    }

    cout << std::fixed << std::setprecision(5);
    cout << "[Calibration] Static zero bias X=" << calibration_.accel_bias_x
         << " m/s^2, stddev=" << calibration_.accel_x_stddev << " m/s^2" << endl;

    if (!upload_to_server)
    {
        return true;
    }

    string error_msg;

    if (!ensure_authenticated(&error_msg))
    {
        cout << "[Failure] Auth failed during calibration upload: " << error_msg << endl;
        return false;
    }

    int created_id = 0;
    long status_code = 0;

    if (http_client_.upload_calibration(config_.bench_id, calibration_, &created_id, &status_code, &error_msg))
    {
        last_calibration_id_ = created_id;
        cout << "[HTTP] Uploaded calibration id=" << last_calibration_id_ << endl;
        return true;
    }

    if (status_code == 403 && http_client_.fetch_latest_calibration_id(config_.bench_id, &created_id, &error_msg))
    {
        last_calibration_id_ = created_id;
        cout << "[HTTP] Role cannot create calibrations (403); using bench calibration id="
             << last_calibration_id_ << endl;
        return true;
    }

    cout << "[Failure] Calibration sync failed: " << error_msg << endl;
    return false;
}

bool IotDevice::acquire_run_into_buffer (
    double duration_sec,
    double target_distance_m,
    bool inject_corrupted_sample
)
{
    set_power_mode(PowerMode::ACTIVE);

    vector<ImuSample> imu_samples;
    vector<EncoderEvent> encoder_events;
    double bias_for_sim = calibration_.valid ? calibration_.accel_bias_x + 0.004 : kSimulatedBiasX;

    simulate_experiment_run(
        config_.sampling_rate_hz,
        duration_sec,
        target_distance_m,
        config_.encoder_ticks_per_meter,
        bias_for_sim,
        inject_corrupted_sample,
        &imu_samples,
        &encoder_events
    );

    size_t invalid_checksums = 0;

    for (size_t i = 0; i < imu_samples.size(); ++i)
    {
        if (!imu_samples[i].checksum_valid)
        {
            ++invalid_checksums;
        }

        imu_buffer_.push(imu_samples[i]);
    }

    for (size_t i = 0; i < encoder_events.size(); ++i)
    {
        encoder_buffer_.push_back(encoder_events[i]);
    }

    double bias_estimate = calibration_.valid ? calibration_.accel_bias_x : 0.0;
    double local_displacement = estimate_local_displacement_m(
        imu_samples.data(),
        imu_samples.size(),
        bias_estimate
    );

    uptime_ms_ += static_cast<int64_t>(duration_sec * 1000.0);
    watchdog_.feed(uptime_ms_);

    cout << std::fixed << std::setprecision(4);
    cout << "[Run] Acquired " << imu_samples.size() << " IMU samples (" << invalid_checksums
         << " corrupted) and " << encoder_events.size() << " encoder events" << endl;
    cout << "[Run] Local IMU displacement estimate=" << local_displacement
         << " m vs encoder target=" << target_distance_m << " m" << endl;
    cout << "[Buffer] Ring buffer holds " << imu_buffer_.size() << "/" << imu_buffer_.capacity()
         << " samples (dropped=" << imu_buffer_.dropped_count() << ")" << endl;

    return true;
}

bool IotDevice::flush_buffer_to_server (const string& session_title)
{
    if (imu_buffer_.size() == 0 || encoder_buffer_.empty())
    {
        cout << "[Failure] Buffers are empty; run acquisition first" << endl;
        return false;
    }

    string health_status;

    if (!http_client_.check_health(&health_status))
    {
        cout << "[Buffer] Server unreachable; keeping " << imu_buffer_.size()
             << " IMU samples in ring buffer for later retry" << endl;
        return false;
    }

    string error_msg;

    if (!ensure_authenticated(&error_msg))
    {
        cout << "[Failure] Authentication failed: " << error_msg << endl;
        return false;
    }

    if (last_calibration_id_ <= 0)
    {
        if (!calibration_.valid)
        {
            run_static_calibration(false);
        }

        int cal_id = 0;
        long status_code = 0;

        if (!http_client_.upload_calibration(config_.bench_id, calibration_, &cal_id, &status_code, &error_msg))
        {
            if (status_code != 403 || !http_client_.fetch_latest_calibration_id(config_.bench_id, &cal_id, &error_msg))
            {
                cout << "[Failure] Calibration sync failed: " << error_msg << endl;
                return false;
            }
        }

        last_calibration_id_ = cal_id;
    }

    int session_id = 0;
    string notes = "IoT client " + config_.serial_number + " (" + config_.firmware_version + ")";

    if (!http_client_.create_session(config_.bench_id, last_calibration_id_, session_title, notes, &session_id, &error_msg))
    {
        cout << "[Failure] Session creation failed: " << error_msg << endl;
        return false;
    }

    last_session_id_ = session_id;
    cout << "[HTTP] Created experiment session id=" << session_id << endl;

    size_t uploaded_batches = 0;
    size_t uploaded_samples = 0;

    while (imu_buffer_.size() > 0)
    {
        vector<ImuSample> batch = imu_buffer_.pop_batch(config_.batch_size);

        if (!http_client_.upload_imu_batch(session_id, batch, &error_msg))
        {
            cout << "[Failure] IMU batch upload failed: " << error_msg << endl;
            return false;
        }

        ++uploaded_batches;
        uploaded_samples += batch.size();
        uptime_ms_ += 100;
        watchdog_.feed(uptime_ms_);
    }

    if (!http_client_.upload_encoder_batch(session_id, encoder_buffer_, &error_msg))
    {
        cout << "[Failure] Encoder batch upload failed: " << error_msg << endl;
        return false;
    }

    size_t uploaded_events = encoder_buffer_.size();
    encoder_buffer_.clear();

    double max_drift_m = 0.0;
    double rms_error_m = 0.0;

    if (!http_client_.trigger_drift_calculation(session_id, &max_drift_m, &rms_error_m, &error_msg))
    {
        cout << "[Failure] Server drift calculation failed: " << error_msg << endl;
        return false;
    }

    cout << std::fixed << std::setprecision(5);
    cout << "[Result] Uploaded " << uploaded_samples << " IMU samples in " << uploaded_batches
         << " batches and " << uploaded_events << " encoder events" << endl;
    cout << "[Result] Server drift analysis: max_drift_m=" << max_drift_m
         << " m, rms_error_m=" << rms_error_m << " m" << endl;

    set_power_mode(PowerMode::LIGHT_SLEEP);
    return true;
}

void IotDevice::print_status () const
{
    print_config(config_);
    cout << "[Status] Calibration valid: " << (calibration_.valid ? "yes" : "no")
         << " | Last session ID: " << last_session_id_
         << " | Reboots: " << reboot_count_ << endl;
    cout << "[Status] Buffered IMU samples: " << imu_buffer_.size()
         << "/" << imu_buffer_.capacity()
         << " | Buffered encoder events: " << encoder_buffer_.size() << endl;
    cout << "[Watchdog] Timeout: " << watchdog_.timeout_ms() << " ms | Expired: "
         << (watchdog_.is_expired(uptime_ms_) ? "yes" : "no") << endl;
}

const DeviceConfig& IotDevice::config () const
{
    return config_;
}

const CalibrationData& IotDevice::calibration () const
{
    return calibration_;
}

size_t IotDevice::buffered_imu_count () const
{
    return imu_buffer_.size();
}

size_t IotDevice::buffered_encoder_count () const
{
    return encoder_buffer_.size();
}

int IotDevice::last_session_id () const
{
    return last_session_id_;
}

int IotDevice::reboot_count () const
{
    return reboot_count_;
}
