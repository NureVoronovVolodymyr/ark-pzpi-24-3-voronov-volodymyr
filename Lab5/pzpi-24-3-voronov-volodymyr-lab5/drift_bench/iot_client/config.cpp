#include "config.hpp"

#include <cstdlib>
#include <fstream>
#include <iostream>

using std::cout;
using std::endl;
using std::ifstream;
using std::ofstream;
using std::string;

namespace
{
    const int kMinSamplingRateHz = 10;
    const int kMaxSamplingRateHz = 1000;
    const size_t kMinBatchSize = 2;
    const size_t kMaxBatchSize = 1000;
    const size_t kMinBufferCapacity = 16;
    const size_t kMinCalibrationSamples = 10;
    const int kMinWatchdogMs = 500;

    string trim_text (const string& value)
    {
        size_t start = 0;

        while (start < value.size() && (value[start] == ' ' || value[start] == '\t' || value[start] == '\r'))
        {
            ++start;
        }

        size_t end = value.size();

        while (end > start && (value[end - 1] == ' ' || value[end - 1] == '\t' || value[end - 1] == '\r'))
        {
            --end;
        }

        return value.substr(start, end - start);
    }

    bool parse_int_strict (const string& text, int* out_value)
    {
        if (out_value == nullptr || text.empty())
        {
            return false;
        }

        char* end_ptr = nullptr;
        long parsed = std::strtol(text.c_str(), &end_ptr, 10);

        if (end_ptr == nullptr || *end_ptr != '\0')
        {
            return false;
        }

        *out_value = static_cast<int>(parsed);
        return true;
    }

    bool parse_double_strict (const string& text, double* out_value)
    {
        if (out_value == nullptr || text.empty())
        {
            return false;
        }

        char* end_ptr = nullptr;
        double parsed = std::strtod(text.c_str(), &end_ptr);

        if (end_ptr == nullptr || *end_ptr != '\0')
        {
            return false;
        }

        *out_value = parsed;
        return true;
    }
}

DeviceConfig make_default_config ()
{
    DeviceConfig config;
    config.serial_number = "DB-ESP32-001";
    config.firmware_version = "v1.4.0";
    config.wifi_ssid = "DriftBench-Lab-WiFi";
    config.wifi_password = "LabNetworkPassword";
    config.server_url = "http://127.0.0.1:8000";

    const char* env_server_url = std::getenv("IOT_SERVER_URL");
    if (env_server_url != nullptr)
    {
        string trimmed_url = trim_text(env_server_url);
        if (trimmed_url.find("http://") == 0 || trimmed_url.find("https://") == 0)
        {
            config.server_url = trimmed_url;
        }
    }

    config.api_email = "o.kovalenko@driftbench.ua";
    config.api_password = "BenchResearch2025!";
    config.bench_id = 1;
    config.sampling_rate_hz = 100;
    config.batch_size = 50;
    config.ring_buffer_capacity = 512;
    config.encoder_ticks_per_meter = 2000.0;
    config.calibration_samples = 50;
    config.watchdog_timeout_ms = 5000;
    config.power_mode = PowerMode::ACTIVE;

    return config;
}

string power_mode_to_string (PowerMode mode)
{
    if (mode == PowerMode::ACTIVE)
    {
        return "active";
    }

    if (mode == PowerMode::LIGHT_SLEEP)
    {
        return "light_sleep";
    }

    return "deep_sleep";
}

bool parse_power_mode (const string& text, PowerMode* out_mode)
{
    if (out_mode == nullptr)
    {
        return false;
    }

    if (text == "active")
    {
        *out_mode = PowerMode::ACTIVE;
        return true;
    }

    if (text == "light_sleep")
    {
        *out_mode = PowerMode::LIGHT_SLEEP;
        return true;
    }

    if (text == "deep_sleep")
    {
        *out_mode = PowerMode::DEEP_SLEEP;
        return true;
    }

    return false;
}

bool validate_config (const DeviceConfig& config, string* error_message)
{
    if (config.serial_number.size() < 3)
    {
        if (error_message != nullptr)
        {
            *error_message = "Serial number must contain at least 3 characters";
        }

        return false;
    }

    if (config.wifi_ssid.empty())
    {
        if (error_message != nullptr)
        {
            *error_message = "Wi-Fi SSID cannot be empty";
        }

        return false;
    }

    if (config.server_url.find("http://") != 0 && config.server_url.find("https://") != 0)
    {
        if (error_message != nullptr)
        {
            *error_message = "Server URL must start with http:// or https://";
        }

        return false;
    }

    if (config.bench_id <= 0)
    {
        if (error_message != nullptr)
        {
            *error_message = "Bench ID must be positive";
        }

        return false;
    }

    if (config.sampling_rate_hz < kMinSamplingRateHz || config.sampling_rate_hz > kMaxSamplingRateHz)
    {
        if (error_message != nullptr)
        {
            *error_message = "Sampling rate must be between 10 and 1000 Hz";
        }

        return false;
    }

    if (config.batch_size < kMinBatchSize || config.batch_size > kMaxBatchSize)
    {
        if (error_message != nullptr)
        {
            *error_message = "Batch size must be between 2 and 1000";
        }

        return false;
    }

    if (config.ring_buffer_capacity < kMinBufferCapacity || config.ring_buffer_capacity < config.batch_size)
    {
        if (error_message != nullptr)
        {
            *error_message = "Ring buffer capacity must be >= 16 and >= batch size";
        }

        return false;
    }

    if (config.encoder_ticks_per_meter <= 0.0)
    {
        if (error_message != nullptr)
        {
            *error_message = "Encoder ticks per meter must be positive";
        }

        return false;
    }

    if (config.calibration_samples < kMinCalibrationSamples)
    {
        if (error_message != nullptr)
        {
            *error_message = "Calibration sample count must be at least 10";
        }

        return false;
    }

    if (config.watchdog_timeout_ms < kMinWatchdogMs)
    {
        if (error_message != nullptr)
        {
            *error_message = "Watchdog timeout must be at least 500 ms";
        }

        return false;
    }

    return true;
}

bool save_config (const string& file_path, const DeviceConfig& config)
{
    string validation_error;

    if (!validate_config(config, &validation_error))
    {
        return false;
    }

    ofstream out_file(file_path);

    if (!out_file.is_open())
    {
        return false;
    }

    out_file << "serial_number=" << config.serial_number << endl;
    out_file << "firmware_version=" << config.firmware_version << endl;
    out_file << "wifi_ssid=" << config.wifi_ssid << endl;
    out_file << "wifi_password=" << config.wifi_password << endl;
    out_file << "server_url=" << config.server_url << endl;
    out_file << "api_email=" << config.api_email << endl;
    out_file << "api_password=" << config.api_password << endl;
    out_file << "bench_id=" << config.bench_id << endl;
    out_file << "sampling_rate_hz=" << config.sampling_rate_hz << endl;
    out_file << "batch_size=" << config.batch_size << endl;
    out_file << "ring_buffer_capacity=" << config.ring_buffer_capacity << endl;
    out_file << "encoder_ticks_per_meter=" << config.encoder_ticks_per_meter << endl;
    out_file << "calibration_samples=" << config.calibration_samples << endl;
    out_file << "watchdog_timeout_ms=" << config.watchdog_timeout_ms << endl;
    out_file << "power_mode=" << power_mode_to_string(config.power_mode) << endl;

    return out_file.good();
}

bool load_config (const string& file_path, DeviceConfig* out_config)
{
    if (out_config == nullptr)
    {
        return false;
    }

    ifstream in_file(file_path);

    if (!in_file.is_open())
    {
        return false;
    }

    DeviceConfig loaded = make_default_config();
    string line;

    while (std::getline(in_file, line))
    {
        string cleaned = trim_text(line);

        if (cleaned.empty() || cleaned[0] == '#')
        {
            continue;
        }

        size_t separator = cleaned.find('=');

        if (separator == string::npos)
        {
            continue;
        }

        string key = trim_text(cleaned.substr(0, separator));
        string value = trim_text(cleaned.substr(separator + 1));

        if (key == "serial_number")
        {
            loaded.serial_number = value;
        }
        else if (key == "firmware_version")
        {
            loaded.firmware_version = value;
        }
        else if (key == "wifi_ssid")
        {
            loaded.wifi_ssid = value;
        }
        else if (key == "wifi_password")
        {
            loaded.wifi_password = value;
        }
        else if (key == "server_url")
        {
            loaded.server_url = value;
        }
        else if (key == "api_email")
        {
            loaded.api_email = value;
        }
        else if (key == "api_password")
        {
            loaded.api_password = value;
        }
        else if (key == "bench_id")
        {
            int parsed = 0;

            if (!parse_int_strict(value, &parsed))
            {
                return false;
            }

            loaded.bench_id = parsed;
        }
        else if (key == "sampling_rate_hz")
        {
            int parsed = 0;

            if (!parse_int_strict(value, &parsed))
            {
                return false;
            }

            loaded.sampling_rate_hz = parsed;
        }
        else if (key == "batch_size")
        {
            int parsed = 0;

            if (!parse_int_strict(value, &parsed) || parsed <= 0)
            {
                return false;
            }

            loaded.batch_size = static_cast<size_t>(parsed);
        }
        else if (key == "ring_buffer_capacity")
        {
            int parsed = 0;

            if (!parse_int_strict(value, &parsed) || parsed <= 0)
            {
                return false;
            }

            loaded.ring_buffer_capacity = static_cast<size_t>(parsed);
        }
        else if (key == "encoder_ticks_per_meter")
        {
            double parsed = 0.0;

            if (!parse_double_strict(value, &parsed))
            {
                return false;
            }

            loaded.encoder_ticks_per_meter = parsed;
        }
        else if (key == "calibration_samples")
        {
            int parsed = 0;

            if (!parse_int_strict(value, &parsed) || parsed <= 0)
            {
                return false;
            }

            loaded.calibration_samples = static_cast<size_t>(parsed);
        }
        else if (key == "watchdog_timeout_ms")
        {
            int parsed = 0;

            if (!parse_int_strict(value, &parsed))
            {
                return false;
            }

            loaded.watchdog_timeout_ms = parsed;
        }
        else if (key == "power_mode")
        {
            PowerMode mode = PowerMode::ACTIVE;

            if (!parse_power_mode(value, &mode))
            {
                return false;
            }

            loaded.power_mode = mode;
        }
    }

    string validation_error;

    if (!validate_config(loaded, &validation_error))
    {
        return false;
    }

    *out_config = loaded;
    return true;
}

bool reset_config_to_defaults (const string& file_path, DeviceConfig* out_config)
{
    if (out_config == nullptr)
    {
        return false;
    }

    DeviceConfig defaults = make_default_config();

    if (!save_config(file_path, defaults))
    {
        return false;
    }

    *out_config = defaults;
    return true;
}

bool apply_ble_command (const string& command, DeviceConfig* config, string* reply)
{
    if (config == nullptr)
    {
        return false;
    }

    string cleaned = trim_text(command);

    if (cleaned == "RESET")
    {
        *config = make_default_config();

        if (reply != nullptr)
        {
            *reply = "Factory defaults restored in memory";
        }

        return true;
    }

    if (cleaned.find("SET ") != 0)
    {
        if (reply != nullptr)
        {
            *reply = "Unsupported BLE command; expected SET key=value or RESET";
        }

        return false;
    }

    string assignment = trim_text(cleaned.substr(4));
    size_t separator = assignment.find('=');

    if (separator == string::npos)
    {
        if (reply != nullptr)
        {
            *reply = "Invalid SET format; expected key=value";
        }

        return false;
    }

    string key = trim_text(assignment.substr(0, separator));
    string value = trim_text(assignment.substr(separator + 1));
    DeviceConfig candidate = *config;

    if (key == "wifi_ssid")
    {
        candidate.wifi_ssid = value;
    }
    else if (key == "wifi_password")
    {
        candidate.wifi_password = value;
    }
    else if (key == "server_url")
    {
        candidate.server_url = value;
    }
    else if (key == "api_email")
    {
        candidate.api_email = value;
    }
    else if (key == "api_password")
    {
        candidate.api_password = value;
    }
    else if (key == "bench_id")
    {
        int parsed = 0;

        if (!parse_int_strict(value, &parsed))
        {
            if (reply != nullptr)
            {
                *reply = "bench_id must be an integer";
            }

            return false;
        }

        candidate.bench_id = parsed;
    }
    else if (key == "sampling_rate_hz")
    {
        int parsed = 0;

        if (!parse_int_strict(value, &parsed))
        {
            if (reply != nullptr)
            {
                *reply = "sampling_rate_hz must be an integer";
            }

            return false;
        }

        candidate.sampling_rate_hz = parsed;
    }
    else if (key == "batch_size")
    {
        int parsed = 0;

        if (!parse_int_strict(value, &parsed) || parsed <= 0)
        {
            if (reply != nullptr)
            {
                *reply = "batch_size must be a positive integer";
            }

            return false;
        }

        candidate.batch_size = static_cast<size_t>(parsed);
    }
    else if (key == "encoder_ticks_per_meter")
    {
        double parsed = 0.0;

        if (!parse_double_strict(value, &parsed))
        {
            if (reply != nullptr)
            {
                *reply = "encoder_ticks_per_meter must be a number";
            }

            return false;
        }

        candidate.encoder_ticks_per_meter = parsed;
    }
    else if (key == "watchdog_timeout_ms")
    {
        int parsed = 0;

        if (!parse_int_strict(value, &parsed))
        {
            if (reply != nullptr)
            {
                *reply = "watchdog_timeout_ms must be an integer";
            }

            return false;
        }

        candidate.watchdog_timeout_ms = parsed;
    }
    else if (key == "power_mode")
    {
        PowerMode parsed_mode = PowerMode::ACTIVE;

        if (!parse_power_mode(value, &parsed_mode))
        {
            if (reply != nullptr)
            {
                *reply = "power_mode must be active, light_sleep, or deep_sleep";
            }

            return false;
        }

        candidate.power_mode = parsed_mode;
    }
    else
    {
        if (reply != nullptr)
        {
            *reply = "Unknown configuration parameter: " + key;
        }

        return false;
    }

    string validation_error;

    if (!validate_config(candidate, &validation_error))
    {
        if (reply != nullptr)
        {
            *reply = validation_error;
        }

        return false;
    }

    *config = candidate;

    if (reply != nullptr)
    {
        *reply = "Updated " + key + " successfully";
    }

    return true;
}

void print_config (const DeviceConfig& config)
{
    cout << "[Config] Serial: " << config.serial_number << " (" << config.firmware_version << ")" << endl;
    cout << "[Config] Wi-Fi SSID: " << config.wifi_ssid << endl;
    cout << "[Config] Server URL: " << config.server_url << " | Bench ID: " << config.bench_id << endl;
    cout << "[Config] Sampling rate: " << config.sampling_rate_hz << " Hz | Batch size: " << config.batch_size << endl;
    cout << "[Config] Ring buffer capacity: " << config.ring_buffer_capacity << " samples" << endl;
    cout << "[Config] Encoder scale: " << config.encoder_ticks_per_meter << " ticks/m" << endl;
    cout << "[Config] Watchdog timeout: " << config.watchdog_timeout_ms << " ms | Power mode: "
         << power_mode_to_string(config.power_mode) << endl;
}
