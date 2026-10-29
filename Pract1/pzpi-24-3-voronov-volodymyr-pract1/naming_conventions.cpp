// Приклад дотримання правил
class ImuTracker {
private:
    float m_bias; // варіант із префіксом m_
    State state_; // варіант Google Style із суфіксом _
 
public:
    static constexpr float kMaxSpeed = 299792.4f;
 
    void readSensorData();
    double raw_acceleration;
};