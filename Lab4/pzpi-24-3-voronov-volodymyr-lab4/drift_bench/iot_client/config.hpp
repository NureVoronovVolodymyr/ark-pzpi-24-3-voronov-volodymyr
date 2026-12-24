#pragma once

#include <cstddef>
#include <string>

using std::string;

enum class PowerMode
{
    ACTIVE,
    LIGHT_SLEEP,
    DEEP_SLEEP
};

struct DeviceConfig
{
    string serial_number;
    string firmware_version;
    string wifi_ssid;
    string wifi_password;
    string server_url;
    string api_email;
    string api_password;
    int bench_id;
    int sampling_rate_hz;
    size_t batch_size;
    size_t ring_buffer_capacity;
    double encoder_ticks_per_meter;
    size_t calibration_samples;
    int watchdog_timeout_ms;
    PowerMode power_mode;
};

DeviceConfig make_default_config ();

string power_mode_to_string (PowerMode mode);

bool parse_power_mode (const string& text, PowerMode* out_mode);

bool validate_config (const DeviceConfig& config, string* error_message);

bool save_config (const string& file_path, const DeviceConfig& config);

bool load_config (const string& file_path, DeviceConfig* out_config);

bool reset_config_to_defaults (const string& file_path, DeviceConfig* out_config);

bool apply_ble_command (const string& command, DeviceConfig* config, string* reply);

void print_config (const DeviceConfig& config);
