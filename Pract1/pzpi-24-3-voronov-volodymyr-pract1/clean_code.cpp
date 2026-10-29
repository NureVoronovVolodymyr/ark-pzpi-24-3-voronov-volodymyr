#include <iostream>
#include <memory>
#include <vector>

namespace navigation::filters {

/**
 * @brief Базовий інтерфейс для алгоритмів фільтрації інерційних даних.
 * Забезпечує поліморфну обробку сигналів у реальному часі.
 */
class IFilter {
public:
    virtual ~IFilter() = default;

    /**
     * @brief Оновлює внутрішній стан фільтра на основі нового відліку.
     * @param rawValue Сире значення з сенсора.
     * @return Відфільтроване значення фізичної величини.
     */
    [[nodiscard]] virtual double update(double rawValue) noexcept = 0;
};

/**
 * @brief Комплементарний фільтр для об'єднання даних гіроскопа та акселерометра.
 */
class ComplementaryFilter final : public IFilter {
public:
    // Коефіцієнт 0.98 обрано для усунення високочастотного шуму акселерометра:
    // 98% ваги надається інтегралу гіроскопа, 2% — вектору гравітації для корекції дрейфу.
    static constexpr double kAlpha = 0.98;
    static constexpr double kGravity = 9.81;

    [[nodiscard]] double update(double rawValue) noexcept override {
        state_ = kAlpha * rawValue + (1.0 - kAlpha) * kGravity;
        
        // FIXME: Додати перевірку на вихід кута за межі діапазону [-180; 180] градусів.
        return state_;
    }

private:
    double state_{0.0};
};

/**
 * @brief Простий фільтр низьких частот для згладжування вібрацій повзунка.
 */
class SimpleLowPassFilter final : public IFilter {
public:
    // Коефіцієнт згладжування для придушення механічного деренчання рейки стенда.
    static constexpr double kGain = 0.5;

    [[nodiscard]] double update(double rawValue) noexcept override {
        state_ += kGain * (rawValue - state_);
        return state_;
    }

    // TODO: Додати розрахунок динамічного коефіцієнта згладжування залежно від швидкості руху.
    void adaptGainToVelocity(double /*currentVelocity*/) noexcept {
        // Заглушка для майбутньої реалізації адаптивного алгоритму
    }

private:
    double state_{0.0};
};

} // namespace navigation::filters

int main() {
    using namespace navigation::filters;

    std::vector<std::unique_ptr<IFilter>> activeFilters;
    activeFilters.push_back(std::make_unique<ComplementaryFilter>());
    activeFilters.push_back(std::make_unique<SimpleLowPassFilter>());

    constexpr double kInputSignal = 10.5;

    for (const auto& filter : activeFilters) {
        std::cout << "Filtered value: " << filter->update(kInputSignal) << '\n';
    }

    return 0;
}