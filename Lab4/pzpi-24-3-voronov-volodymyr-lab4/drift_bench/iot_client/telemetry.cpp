#include "telemetry.hpp"

#include <cmath>
#include <cstdint>

using std::vector;

namespace
{
    const double kGravityMps2 = 9.81;
    const double kMicrosecondsPerSecond = 1000000.0;
    const double kPi = 3.14159265358979323846;

    int64_t quantize_milli (double value)
    {
        return static_cast<int64_t>(std::llround(value * 1000.0));
    }
}

ImuRingBuffer::ImuRingBuffer (size_t capacity)
    : storage_(capacity > 0 ? capacity : 1),
      head_(0),
      count_(0),
      dropped_(0)
{
}

void ImuRingBuffer::push (const ImuSample& sample)
{
    size_t cap = storage_.size();

    if (count_ == cap)
    {
        storage_[head_] = sample;
        head_ = (head_ + 1) % cap;
        ++dropped_;
        return;
    }

    size_t tail = (head_ + count_) % cap;
    storage_[tail] = sample;
    ++count_;
}

vector<ImuSample> ImuRingBuffer::pop_batch (size_t max_count)
{
    vector<ImuSample> batch;
    size_t take_count = max_count < count_ ? max_count : count_;
    size_t cap = storage_.size();

    batch.reserve(take_count);

    for (size_t i = 0; i < take_count; ++i)
    {
        batch.push_back(storage_[head_]);
        head_ = (head_ + 1) % cap;
        --count_;
    }

    return batch;
}

size_t ImuRingBuffer::size () const
{
    return count_;
}

size_t ImuRingBuffer::capacity () const
{
    return storage_.size();
}

size_t ImuRingBuffer::dropped_count () const
{
    return dropped_;
}

void ImuRingBuffer::clear ()
{
    head_ = 0;
    count_ = 0;
    dropped_ = 0;
}

uint32_t compute_sample_checksum (const ImuSample& sample)
{
    uint32_t hash = 2166136261u;
    int64_t fields[7] = {
        sample.timestamp_us,
        quantize_milli(sample.ax),
        quantize_milli(sample.ay),
        quantize_milli(sample.az),
        quantize_milli(sample.gx),
        quantize_milli(sample.gy),
        quantize_milli(sample.gz)
    };

    for (size_t i = 0; i < 7; ++i)
    {
        uint64_t raw = static_cast<uint64_t>(fields[i]);

        for (size_t byte_index = 0; byte_index < 8; ++byte_index)
        {
            uint32_t byte_value = static_cast<uint32_t>((raw >> (byte_index * 8)) & 0xFFu);
            hash ^= byte_value;
            hash *= 16777619u;
        }
    }

    return hash;
}

bool verify_sample_checksum (const ImuSample& sample)
{
    return sample.checksum == compute_sample_checksum(sample);
}

double ticks_to_meters (int64_t ticks, double ticks_per_meter)
{
    if (ticks_per_meter <= 0.0)
    {
        return 0.0;
    }

    return static_cast<double>(ticks) / ticks_per_meter;
}

CalibrationData calculate_static_calibration (
    const ImuSample* samples,
    size_t count,
    double encoder_ticks_per_meter,
    double max_allowed_stddev
)
{
    CalibrationData result;
    result.accel_bias_x = 0.0;
    result.accel_bias_y = 0.0;
    result.accel_bias_z = 0.0;
    result.gyro_bias_x = 0.0;
    result.gyro_bias_y = 0.0;
    result.gyro_bias_z = 0.0;
    result.encoder_ticks_per_meter = encoder_ticks_per_meter;
    result.accel_x_stddev = 0.0;
    result.valid = false;

    if (samples == nullptr || count < 10 || encoder_ticks_per_meter <= 0.0)
    {
        return result;
    }

    double sum_ax = 0.0;
    double sum_ay = 0.0;
    double sum_az = 0.0;
    double sum_gx = 0.0;
    double sum_gy = 0.0;
    double sum_gz = 0.0;
    size_t valid_count = 0;

    for (size_t i = 0; i < count; ++i)
    {
        if (!samples[i].checksum_valid)
        {
            continue;
        }

        sum_ax += samples[i].ax;
        sum_ay += samples[i].ay;
        sum_az += samples[i].az - kGravityMps2;
        sum_gx += samples[i].gx;
        sum_gy += samples[i].gy;
        sum_gz += samples[i].gz;
        ++valid_count;
    }

    if (valid_count < 10)
    {
        return result;
    }

    double inv_count = 1.0 / static_cast<double>(valid_count);
    double mean_ax = sum_ax * inv_count;
    double variance_sum = 0.0;

    for (size_t i = 0; i < count; ++i)
    {
        if (!samples[i].checksum_valid)
        {
            continue;
        }

        double diff = samples[i].ax - mean_ax;
        variance_sum += diff * diff;
    }

    double stddev_ax = std::sqrt(variance_sum * inv_count);

    result.accel_bias_x = mean_ax;
    result.accel_bias_y = sum_ay * inv_count;
    result.accel_bias_z = sum_az * inv_count;
    result.gyro_bias_x = sum_gx * inv_count;
    result.gyro_bias_y = sum_gy * inv_count;
    result.gyro_bias_z = sum_gz * inv_count;
    result.accel_x_stddev = stddev_ax;
    result.valid = (stddev_ax <= max_allowed_stddev);

    return result;
}

double estimate_local_displacement_m (
    const ImuSample* samples,
    size_t count,
    double accel_bias_x
)
{
    if (samples == nullptr || count < 2)
    {
        return 0.0;
    }

    double velocity = 0.0;
    double position = 0.0;
    bool has_previous = false;
    int64_t previous_time_us = 0;
    double previous_accel = 0.0;

    for (size_t i = 0; i < count; ++i)
    {
        if (!samples[i].checksum_valid)
        {
            continue;
        }

        double corrected_accel = samples[i].ax - accel_bias_x;

        if (!has_previous)
        {
            previous_time_us = samples[i].timestamp_us;
            previous_accel = corrected_accel;
            has_previous = true;
            continue;
        }

        if (samples[i].timestamp_us <= previous_time_us)
        {
            continue;
        }

        double dt_sec = static_cast<double>(samples[i].timestamp_us - previous_time_us) / kMicrosecondsPerSecond;
        double next_velocity = velocity + 0.5 * (previous_accel + corrected_accel) * dt_sec;
        position += 0.5 * (velocity + next_velocity) * dt_sec;

        velocity = next_velocity;
        previous_time_us = samples[i].timestamp_us;
        previous_accel = corrected_accel;
    }

    return position;
}

vector<ImuSample> simulate_stationary_samples (
    size_t sample_count,
    int sampling_rate_hz,
    double true_bias_x,
    double noise_amplitude
)
{
    vector<ImuSample> samples;
    int64_t step_us = static_cast<int64_t>(1000000 / (sampling_rate_hz > 0 ? sampling_rate_hz : 100));

    samples.reserve(sample_count);

    for (size_t i = 0; i < sample_count; ++i)
    {
        double phase = static_cast<double>(i) * 0.7;
        double noise = noise_amplitude * std::sin(phase);

        ImuSample sample;
        sample.timestamp_us = static_cast<int64_t>(i) * step_us;
        sample.ax = true_bias_x + noise;
        sample.ay = -0.008 + 0.5 * noise;
        sample.az = kGravityMps2 + 0.015 + 0.3 * noise;
        sample.gx = -0.0012;
        sample.gy = 0.0008;
        sample.gz = -0.0004;
        sample.checksum = compute_sample_checksum(sample);
        sample.checksum_valid = verify_sample_checksum(sample);
        samples.push_back(sample);
    }

    return samples;
}

void simulate_experiment_run (
    int sampling_rate_hz,
    double duration_sec,
    double target_distance_m,
    double encoder_ticks_per_meter,
    double residual_bias_x,
    bool inject_corrupted_sample,
    vector<ImuSample>* out_imu_samples,
    vector<EncoderEvent>* out_encoder_events
)
{
    if (out_imu_samples == nullptr || out_encoder_events == nullptr)
    {
        return;
    }

    out_imu_samples->clear();
    out_encoder_events->clear();

    int safe_rate = sampling_rate_hz > 0 ? sampling_rate_hz : 100;
    size_t total_steps = static_cast<size_t>(std::llround(duration_sec * static_cast<double>(safe_rate)));

    if (total_steps < 4)
    {
        total_steps = 4;
    }

    int64_t step_us = static_cast<int64_t>(1000000 / safe_rate);
    double total_time = static_cast<double>(total_steps) * static_cast<double>(step_us) / kMicrosecondsPerSecond;

    // Smooth sinusoidal-velocity profile along the linear rail:
    // x(t) = L * (t / T - sin(2*pi*t/T) / (2*pi))
    // a(t) = L * (2*pi / T^2) * sin(2*pi*t/T)
    for (size_t i = 0; i <= total_steps; ++i)
    {
        int64_t timestamp_us = static_cast<int64_t>(i) * step_us;
        double t = static_cast<double>(timestamp_us) / kMicrosecondsPerSecond;
        double angle = 2.0 * kPi * (t / total_time);
        double true_accel_x = target_distance_m * (2.0 * kPi / (total_time * total_time)) * std::sin(angle);
        double sensor_noise = 0.003 * std::cos(static_cast<double>(i) * 1.1);

        ImuSample sample;
        sample.timestamp_us = timestamp_us;
        sample.ax = true_accel_x + residual_bias_x + sensor_noise;
        sample.ay = -0.008;
        sample.az = kGravityMps2 + 0.015;
        sample.gx = -0.0012;
        sample.gy = 0.0008;
        sample.gz = -0.0004;
        sample.checksum = compute_sample_checksum(sample);

        if (inject_corrupted_sample && i == total_steps / 2)
        {
            sample.checksum ^= 0xFFu;
        }

        sample.checksum_valid = verify_sample_checksum(sample);
        out_imu_samples->push_back(sample);
    }

    size_t encoder_marks = 6;

    for (size_t m = 0; m < encoder_marks; ++m)
    {
        size_t step_index = (m * total_steps) / (encoder_marks - 1);
        int64_t timestamp_us = static_cast<int64_t>(step_index) * step_us;
        double t = static_cast<double>(timestamp_us) / kMicrosecondsPerSecond;
        double ratio = t / total_time;
        double true_position = target_distance_m * (ratio - std::sin(2.0 * kPi * ratio) / (2.0 * kPi));
        int64_t ticks = static_cast<int64_t>(std::llround(true_position * encoder_ticks_per_meter));

        EncoderEvent event;
        event.timestamp_us = timestamp_us;
        event.ticks = ticks;
        event.position_m = ticks_to_meters(ticks, encoder_ticks_per_meter);

        if (m == 0)
        {
            event.event_type = "start_switch";
        }
        else if (m + 1 == encoder_marks)
        {
            event.event_type = "end_switch";
        }
        else
        {
            event.event_type = "tick";
        }

        out_encoder_events->push_back(event);
    }
}
