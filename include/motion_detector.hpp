#pragma once

#include <array>
#include <cstddef>
#include <cstdint>

struct AccelSample {
    std::int16_t x{0};
    std::int16_t y{0};
    std::int16_t z{0};
};

enum class MotionState : std::uint8_t {
    Unknown,
    Still,
    Moving
};

template <std::size_t WindowSize>
class MotionDetector {
    static_assert(WindowSize >= 2, "Okno musi mat aspon 2 vzorky");

public:
    constexpr explicit MotionDetector(std::int32_t threshold)
        : threshold_(threshold) {}

    MotionState update(const AccelSample& sample) {
        window_[index_] = sample;
        index_ = (index_ + 1) % WindowSize;
        if (count_ < WindowSize) {
            ++count_;
            if (count_ < WindowSize) {
                return MotionState::Unknown;
            }
        }

        std::int16_t min_x = window_[0].x;
        std::int16_t max_x = window_[0].x;
        std::int16_t min_y = window_[0].y;
        std::int16_t max_y = window_[0].y;
        std::int16_t min_z = window_[0].z;
        std::int16_t max_z = window_[0].z;

        for (std::size_t i = 1; i < WindowSize; ++i) {
            if (window_[i].x < min_x) { min_x = window_[i].x; }
            if (window_[i].x > max_x) { max_x = window_[i].x; }
            if (window_[i].y < min_y) { min_y = window_[i].y; }
            if (window_[i].y > max_y) { max_y = window_[i].y; }
            if (window_[i].z < min_z) { min_z = window_[i].z; }
            if (window_[i].z > max_z) { max_z = window_[i].z; }
        }

        const std::int32_t spread_x =
            static_cast<std::int32_t>(max_x) - static_cast<std::int32_t>(min_x);
        const std::int32_t spread_y =
            static_cast<std::int32_t>(max_y) - static_cast<std::int32_t>(min_y);
        const std::int32_t spread_z =
            static_cast<std::int32_t>(max_z) - static_cast<std::int32_t>(min_z);
        last_score_ = spread_x + spread_y + spread_z;

        return (last_score_ > threshold_) ? MotionState::Moving : MotionState::Still;
    }

    std::int32_t last_score() const { return last_score_; }

    void reset() {
        index_ = 0;
        count_ = 0;
        last_score_ = 0;
    }

private:
    std::array<AccelSample, WindowSize> window_{};
    std::size_t index_{0};
    std::size_t count_{0};
    std::int32_t threshold_{0};
    std::int32_t last_score_{0};
};
