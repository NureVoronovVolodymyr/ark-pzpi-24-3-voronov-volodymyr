#include "http_client.hpp"

#include <cstdlib>
#include <curl/curl.h>
#include <iomanip>
#include <sstream>

using std::ostringstream;
using std::string;
using std::vector;

namespace
{
    size_t write_response_callback (void* contents, size_t size, size_t nmemb, void* user_ptr)
    {
        if (contents == nullptr || user_ptr == nullptr)
        {
            return 0;
        }

        size_t total_bytes = size * nmemb;
        string* response_body = static_cast<string*>(user_ptr);
        response_body->append(static_cast<const char*>(contents), total_bytes);
        return total_bytes;
    }

    string escape_json_string (const string& input)
    {
        ostringstream out;

        for (size_t i = 0; i < input.size(); ++i)
        {
            char ch = input[i];

            if (ch == '"')
            {
                out << "\\\"";
            }
            else if (ch == '\\')
            {
                out << "\\\\";
            }
            else if (ch == '\n')
            {
                out << "\\n";
            }
            else if (ch == '\r')
            {
                out << "\\r";
            }
            else if (ch == '\t')
            {
                out << "\\t";
            }
            else
            {
                out << ch;
            }
        }

        return out.str();
    }

    size_t find_json_value_start (const string& json, const string& key)
    {
        string pattern = "\"" + key + "\"";
        size_t key_pos = json.find(pattern);

        if (key_pos == string::npos)
        {
            return string::npos;
        }

        size_t colon_pos = json.find(':', key_pos + pattern.size());

        if (colon_pos == string::npos)
        {
            return string::npos;
        }

        size_t value_pos = colon_pos + 1;

        while (value_pos < json.size() && (json[value_pos] == ' ' || json[value_pos] == '\t' || json[value_pos] == '\n' || json[value_pos] == '\r'))
        {
            ++value_pos;
        }

        return value_pos;
    }
}

string build_login_json (const string& email, const string& password)
{
    ostringstream out;
    out << "{\"email\":\"" << escape_json_string(email) << "\","
        << "\"password\":\"" << escape_json_string(password) << "\"}";
    return out.str();
}

string build_calibration_json (int bench_id, const CalibrationData& calibration)
{
    ostringstream out;
    out << std::fixed << std::setprecision(6);
    out << "{\"bench_id\":" << bench_id
        << ",\"accel_bias_x\":" << calibration.accel_bias_x
        << ",\"accel_bias_y\":" << calibration.accel_bias_y
        << ",\"accel_bias_z\":" << calibration.accel_bias_z
        << ",\"gyro_bias_x\":" << calibration.gyro_bias_x
        << ",\"gyro_bias_y\":" << calibration.gyro_bias_y
        << ",\"gyro_bias_z\":" << calibration.gyro_bias_z
        << ",\"encoder_ticks_per_meter\":" << calibration.encoder_ticks_per_meter
        << "}";
    return out.str();
}

string build_session_json (int bench_id, int calibration_id, const string& title, const string& notes)
{
    ostringstream out;
    out << "{\"bench_id\":" << bench_id
        << ",\"calibration_id\":" << calibration_id
        << ",\"title\":\"" << escape_json_string(title) << "\""
        << ",\"notes\":\"" << escape_json_string(notes) << "\""
        << ",\"status\":\"completed\"}";
    return out.str();
}

string build_imu_batch_json (const vector<ImuSample>& samples)
{
    ostringstream out;
    out << std::fixed << std::setprecision(6);
    out << "[";

    for (size_t i = 0; i < samples.size(); ++i)
    {
        if (i > 0)
        {
            out << ",";
        }

        out << "{\"timestamp_us\":" << samples[i].timestamp_us
            << ",\"ax\":" << samples[i].ax
            << ",\"ay\":" << samples[i].ay
            << ",\"az\":" << samples[i].az
            << ",\"gx\":" << samples[i].gx
            << ",\"gy\":" << samples[i].gy
            << ",\"gz\":" << samples[i].gz
            << ",\"checksum_valid\":" << (samples[i].checksum_valid ? "true" : "false")
            << "}";
    }

    out << "]";
    return out.str();
}

string build_encoder_batch_json (const vector<EncoderEvent>& events)
{
    ostringstream out;
    out << std::fixed << std::setprecision(6);
    out << "[";

    for (size_t i = 0; i < events.size(); ++i)
    {
        if (i > 0)
        {
            out << ",";
        }

        out << "{\"timestamp_us\":" << events[i].timestamp_us
            << ",\"position_m\":" << events[i].position_m
            << ",\"event_type\":\"" << escape_json_string(events[i].event_type) << "\"}";
    }

    out << "]";
    return out.str();
}

bool extract_json_string (const string& json, const string& key, string* out_value)
{
    if (out_value == nullptr)
    {
        return false;
    }

    size_t pos = find_json_value_start(json, key);

    if (pos == string::npos || pos >= json.size() || json[pos] != '"')
    {
        return false;
    }

    size_t start = pos + 1;
    size_t end = start;

    while (end < json.size() && json[end] != '"')
    {
        if (json[end] == '\\' && end + 1 < json.size())
        {
            end += 2;
            continue;
        }

        ++end;
    }

    if (end >= json.size())
    {
        return false;
    }

    *out_value = json.substr(start, end - start);
    return true;
}

bool extract_json_int (const string& json, const string& key, int* out_value)
{
    if (out_value == nullptr)
    {
        return false;
    }

    size_t pos = find_json_value_start(json, key);

    if (pos == string::npos || pos >= json.size())
    {
        return false;
    }

    const char* start_ptr = json.c_str() + pos;
    char* end_ptr = nullptr;
    long parsed = std::strtol(start_ptr, &end_ptr, 10);

    if (end_ptr == nullptr || end_ptr == start_ptr)
    {
        return false;
    }

    *out_value = static_cast<int>(parsed);
    return true;
}

bool extract_json_double (const string& json, const string& key, double* out_value)
{
    if (out_value == nullptr)
    {
        return false;
    }

    size_t pos = find_json_value_start(json, key);

    if (pos == string::npos || pos >= json.size())
    {
        return false;
    }

    const char* start_ptr = json.c_str() + pos;
    char* end_ptr = nullptr;
    double parsed = std::strtod(start_ptr, &end_ptr);

    if (end_ptr == nullptr || end_ptr == start_ptr)
    {
        return false;
    }

    *out_value = parsed;
    return true;
}

HttpClient::HttpClient (const string& base_url, long timeout_sec)
    : base_url_(base_url),
      bearer_token_(""),
      timeout_sec_(timeout_sec)
{
}

void HttpClient::set_base_url (const string& base_url)
{
    base_url_ = base_url;
}

void HttpClient::set_bearer_token (const string& token)
{
    bearer_token_ = token;
}

void HttpClient::clear_bearer_token ()
{
    bearer_token_.clear();
}

bool HttpClient::has_bearer_token () const
{
    return !bearer_token_.empty();
}

HttpResponse HttpClient::perform_request (
    const string& method,
    const string& path,
    const string& body,
    const string& accept_language
) const
{
    HttpResponse response;
    response.status_code = 0;
    response.body = "";
    response.error = "";
    response.ok = false;

    CURL* curl = curl_easy_init();

    if (curl == nullptr)
    {
        response.error = "Failed to initialize libcurl handle";
        return response;
    }

    string full_url = base_url_ + path;
    struct curl_slist* headers = nullptr;
    headers = curl_slist_append(headers, "Content-Type: application/json");

    string lang_header = "Accept-Language: " + accept_language;
    headers = curl_slist_append(headers, lang_header.c_str());

    if (!bearer_token_.empty())
    {
        string auth_header = "Authorization: Bearer " + bearer_token_;
        headers = curl_slist_append(headers, auth_header.c_str());
    }

    curl_easy_setopt(curl, CURLOPT_URL, full_url.c_str());
    curl_easy_setopt(curl, CURLOPT_HTTPHEADER, headers);
    curl_easy_setopt(curl, CURLOPT_TIMEOUT, timeout_sec_);
    curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, write_response_callback);
    curl_easy_setopt(curl, CURLOPT_WRITEDATA, &response.body);

    if (method == "POST")
    {
        curl_easy_setopt(curl, CURLOPT_POST, 1L);
        curl_easy_setopt(curl, CURLOPT_POSTFIELDS, body.c_str());
        curl_easy_setopt(curl, CURLOPT_POSTFIELDSIZE, static_cast<long>(body.size()));
    }

    CURLcode res = curl_easy_perform(curl);

    if (res != CURLE_OK)
    {
        response.error = curl_easy_strerror(res);
    }
    else
    {
        curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &response.status_code);
        response.ok = (response.status_code >= 200 && response.status_code < 300);
    }

    curl_slist_free_all(headers);
    curl_easy_cleanup(curl);
    return response;
}

HttpResponse HttpClient::get (const string& path, const string& accept_language) const
{
    return perform_request("GET", path, "", accept_language);
}

HttpResponse HttpClient::post_json (const string& path, const string& json_body, const string& accept_language) const
{
    return perform_request("POST", path, json_body, accept_language);
}

bool HttpClient::check_health (string* out_status) const
{
    HttpResponse res = get("/health");

    if (!res.ok)
    {
        return false;
    }

    if (out_status != nullptr)
    {
        string parsed;

        if (extract_json_string(res.body, "status", &parsed))
        {
            *out_status = parsed;
        }
        else
        {
            *out_status = res.body;
        }
    }

    return true;
}

bool HttpClient::authenticate (const string& email, const string& password, string* out_error)
{
    string payload = build_login_json(email, password);
    HttpResponse res = post_json("/api/v1/auth/token", payload);

    if (!res.ok)
    {
        if (out_error != nullptr)
        {
            *out_error = !res.error.empty() ? res.error : res.body;
        }

        return false;
    }

    string token;

    if (!extract_json_string(res.body, "access_token", &token))
    {
        if (out_error != nullptr)
        {
            *out_error = "Server response does not contain access_token";
        }

        return false;
    }

    set_bearer_token(token);
    return true;
}

bool HttpClient::upload_calibration (
    int bench_id,
    const CalibrationData& calibration,
    int* out_calibration_id,
    long* out_status_code,
    string* out_error
) const
{
    string payload = build_calibration_json(bench_id, calibration);
    HttpResponse res = post_json("/api/v1/calibrations", payload);

    if (out_status_code != nullptr)
    {
        *out_status_code = res.status_code;
    }

    if (!res.ok)
    {
        if (out_error != nullptr)
        {
            *out_error = !res.error.empty() ? res.error : res.body;
        }

        return false;
    }

    int created_id = 0;

    if (!extract_json_int(res.body, "id", &created_id))
    {
        if (out_error != nullptr)
        {
            *out_error = "Server response does not contain calibration id";
        }

        return false;
    }

    if (out_calibration_id != nullptr)
    {
        *out_calibration_id = created_id;
    }

    return true;
}

bool HttpClient::fetch_latest_calibration_id (
    int bench_id,
    int* out_calibration_id,
    string* out_error
) const
{
    string path = "/api/v1/calibrations?bench_id=" + std::to_string(bench_id) + "&limit=1";
    HttpResponse res = get(path);

    if (!res.ok)
    {
        if (out_error != nullptr)
        {
            *out_error = !res.error.empty() ? res.error : res.body;
        }

        return false;
    }

    int calibration_id = 0;

    if (!extract_json_int(res.body, "id", &calibration_id))
    {
        if (out_error != nullptr)
        {
            *out_error = "No existing calibration found for bench";
        }

        return false;
    }

    if (out_calibration_id != nullptr)
    {
        *out_calibration_id = calibration_id;
    }

    return true;
}

bool HttpClient::create_session (
    int bench_id,
    int calibration_id,
    const string& title,
    const string& notes,
    int* out_session_id,
    string* out_error
) const
{
    string payload = build_session_json(bench_id, calibration_id, title, notes);
    HttpResponse res = post_json("/api/v1/sessions", payload);

    if (!res.ok)
    {
        if (out_error != nullptr)
        {
            *out_error = !res.error.empty() ? res.error : res.body;
        }

        return false;
    }

    int session_id = 0;

    if (!extract_json_int(res.body, "id", &session_id))
    {
        if (out_error != nullptr)
        {
            *out_error = "Server response does not contain session id";
        }

        return false;
    }

    if (out_session_id != nullptr)
    {
        *out_session_id = session_id;
    }

    return true;
}

bool HttpClient::upload_imu_batch (
    int session_id,
    const vector<ImuSample>& samples,
    string* out_error
) const
{
    string path = "/api/v1/sessions/" + std::to_string(session_id) + "/imu-samples/batch";
    string payload = build_imu_batch_json(samples);
    HttpResponse res = post_json(path, payload);

    if (!res.ok)
    {
        if (out_error != nullptr)
        {
            *out_error = !res.error.empty() ? res.error : res.body;
        }

        return false;
    }

    return true;
}

bool HttpClient::upload_encoder_batch (
    int session_id,
    const vector<EncoderEvent>& events,
    string* out_error
) const
{
    string path = "/api/v1/sessions/" + std::to_string(session_id) + "/encoder-events/batch";
    string payload = build_encoder_batch_json(events);
    HttpResponse res = post_json(path, payload);

    if (!res.ok)
    {
        if (out_error != nullptr)
        {
            *out_error = !res.error.empty() ? res.error : res.body;
        }

        return false;
    }

    return true;
}

bool HttpClient::trigger_drift_calculation (
    int session_id,
    double* out_max_drift_m,
    double* out_rms_error_m,
    string* out_error
) const
{
    string path = "/api/v1/sessions/" + std::to_string(session_id) + "/drift-analysis/calculate";
    HttpResponse res = post_json(path, "{}");

    if (!res.ok)
    {
        if (out_error != nullptr)
        {
            *out_error = !res.error.empty() ? res.error : res.body;
        }

        return false;
    }

    if (out_max_drift_m != nullptr)
    {
        extract_json_double(res.body, "max_drift_m", out_max_drift_m);
    }

    if (out_rms_error_m != nullptr)
    {
        extract_json_double(res.body, "rms_error_m", out_rms_error_m);
    }

    return true;
}
