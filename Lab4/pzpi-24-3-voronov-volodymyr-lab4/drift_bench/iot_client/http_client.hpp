#pragma once

#include "telemetry.hpp"

#include <string>
#include <vector>

using std::string;
using std::vector;

struct HttpResponse
{
    long status_code;
    string body;
    string error;
    bool ok;
};

string build_login_json (const string& email, const string& password);

string build_calibration_json (int bench_id, const CalibrationData& calibration);

string build_session_json (int bench_id, int calibration_id, const string& title, const string& notes);

string build_imu_batch_json (const vector<ImuSample>& samples);

string build_encoder_batch_json (const vector<EncoderEvent>& events);

bool extract_json_string (const string& json, const string& key, string* out_value);

bool extract_json_int (const string& json, const string& key, int* out_value);

bool extract_json_double (const string& json, const string& key, double* out_value);

class HttpClient
{
public:
    explicit HttpClient (const string& base_url, long timeout_sec = 5);

    void set_base_url (const string& base_url);

    void set_bearer_token (const string& token);

    void clear_bearer_token ();

    bool has_bearer_token () const;

    HttpResponse get (const string& path, const string& accept_language = "uk") const;

    HttpResponse post_json (const string& path, const string& json_body, const string& accept_language = "uk") const;

    bool check_health (string* out_status) const;

    bool authenticate (const string& email, const string& password, string* out_error);

    bool upload_calibration (int bench_id, const CalibrationData& calibration, int* out_calibration_id, long* out_status_code, string* out_error) const;

    bool fetch_latest_calibration_id (int bench_id, int* out_calibration_id, string* out_error) const;

    bool create_session (int bench_id, int calibration_id, const string& title, const string& notes, int* out_session_id, string* out_error) const;

    bool upload_imu_batch (int session_id, const vector<ImuSample>& samples, string* out_error) const;

    bool upload_encoder_batch (int session_id, const vector<EncoderEvent>& events, string* out_error) const;

    bool trigger_drift_calculation (int session_id, double* out_max_drift_m, double* out_rms_error_m, string* out_error) const;

private:
    HttpResponse perform_request (const string& method, const string& path, const string& body, const string& accept_language) const;

    string base_url_;
    string bearer_token_;
    long timeout_sec_;
};
