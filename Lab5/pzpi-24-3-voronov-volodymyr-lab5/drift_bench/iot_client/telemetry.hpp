#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

using std::string;
using std::vector;

struct ImuSample
{
    int64_t timestamp_us;
    double ax;
    double ay;
    double az;
    double gx;
    double gy;
    double gz;
    uint32_t checksum;
    bool checksum_valid;
};

struct EncoderEvent
{
    int64_t timestamp_us;
    int64_t ticks;
    double position_m;
    string event_type;
};

struct CalibrationData
{
    double accel_bias_x;
    double accel_bias_y;
    double accel_bias_z;
    double gyro_bias_x;
    double gyro_bias_y;
    double gyro_bias_z;
    double encoder_ticks_per_meter;
    double accel_x_stddev;
    bool valid;
};

class ImuRingBuffer
{
public:
    explicit ImuRingBuffer (size_t capacity);

    void push (const ImuSample& sample);

    vector<ImuSample> pop_batch (size_t max_count);

    size_t size () const;

    size_t capacity () const;

    size_t dropped_count () const;

    void clear ();

private:
    vector<ImuSample> storage_;
    size_t head_;
    size_t count_;
    size_t dropped_;
};

uint32_t compute_sample_checksum (const ImuSample& sample);

bool verify_sample_checksum (const ImuSample& sample);

double ticks_to_meters (int64_t ticks, double ticks_per_meter);

CalibrationData calculate_static_calibration (
    const ImuSample* samples,
    size_t count,
    double encoder_ticks_per_meter,
    double max_allowed_stddev
);

double estimate_local_displacement_m (
    const ImuSample* samples,
    size_t count,
    double accel_bias_x
);

vector<ImuSample> simulate_stationary_samples (
    size_t sample_count,
    int sampling_rate_hz,
    double true_bias_x,
    double noise_amplitude
);

void simulate_experiment_run (
    int sampling_rate_hz,
    double duration_sec,
    double target_distance_m,
    double encoder_ticks_per_meter,
    double residual_bias_x,
    bool inject_corrupted_sample,
    vector<ImuSample>* out_imu_samples,
    vector<EncoderEvent>* out_encoder_events
);
