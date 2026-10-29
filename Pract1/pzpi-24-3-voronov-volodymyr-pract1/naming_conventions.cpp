// Приклад дотримання правил
class ImuTracker {
private:
    float m_bias;
    State state_;
 
public:
    static constexpr float kMaxSpeed = 299792.4f;
 
    void readSensorData();
    double raw_acceleration;
};