#pragma once

#include "motion_detector.hpp"

#include <array>
#include <cstddef>
#include <cstdint>

enum class MotionClass : std::uint8_t {
    Unknown,
    Still,
    Tap,
    Shake
};

struct Features {
    std::int32_t spread{0};
    std::int32_t energy{0};
};

struct Neuron {
    std::int32_t w_spread{0};
    std::int32_t w_energy{0};
    std::int32_t bias{0};
};

template <std::size_t WindowSize>
class TinyClassifier {
    static_assert(WindowSize >= 2, "Okno musi mat aspon 2 vzorky");

public:
    // 0 = POKOJ, 1 = KLOPNUTIE, 2 = TRASENIE
    static constexpr std::array<Neuron, 3> kDefaultNeurons{{
        {-104, -1, 55000}, // POKOJ
        {63, -8, 9783},    // KLOPNUTIE
        {40, 9, -64783}    // TRASENIE
    }};

    constexpr explicit TinyClassifier(
        const std::array<Neuron, 3>& neurons = kDefaultNeurons)
        : neurons_(neurons) {}

    MotionClass update(const AccelSample& sample) {
        window_[index_] = sample;
        index_ = (index_ + 1) % WindowSize;
        if (count_ < WindowSize) {
            ++count_;
            if (count_ < WindowSize) {
                return MotionClass::Unknown;
            }
        }

        last_features_ = extract_features();

        for (std::size_t i = 0; i < 3; ++i) {
            last_scores_[i] =
                neurons_[i].w_spread * last_features_.spread +
                neurons_[i].w_energy * last_features_.energy +
                neurons_[i].bias;
        }

        if (last_scores_[2] > last_scores_[1] && last_scores_[2] > last_scores_[0]) {
            return MotionClass::Shake;
        }
        if (last_scores_[1] > last_scores_[0]) {
            return MotionClass::Tap;
        }
        return MotionClass::Still;
    }

    const Features& last_features() const { return last_features_; }
    const std::array<std::int32_t, 3>& last_scores() const { return last_scores_; }

    void reset() {
        index_ = 0;
        count_ = 0;
        last_features_ = {};
        last_scores_ = {};
    }

private:
    static constexpr std::int32_t abs_i32(std::int32_t v) {
        return (v < 0) ? -v : v;
    }

    Features extract_features() const {
        const AccelSample& first = window_[index_];
        std::int16_t min_x = first.x;
        std::int16_t max_x = first.x;
        std::int16_t min_y = first.y;
        std::int16_t max_y = first.y;
        std::int16_t min_z = first.z;
        std::int16_t max_z = first.z;

        std::int32_t energy = 0;
        AccelSample prev = first;

        for (std::size_t i = 1; i < WindowSize; ++i) {
            const AccelSample& cur = window_[(index_ + i) % WindowSize];
            if (cur.x < min_x) { min_x = cur.x; }
            if (cur.x > max_x) { max_x = cur.x; }
            if (cur.y < min_y) { min_y = cur.y; }
            if (cur.y > max_y) { max_y = cur.y; }
            if (cur.z < min_z) { min_z = cur.z; }
            if (cur.z > max_z) { max_z = cur.z; }

            energy += abs_i32(static_cast<std::int32_t>(cur.x) - static_cast<std::int32_t>(prev.x));
            energy += abs_i32(static_cast<std::int32_t>(cur.y) - static_cast<std::int32_t>(prev.y));
            energy += abs_i32(static_cast<std::int32_t>(cur.z) - static_cast<std::int32_t>(prev.z));
            prev = cur;
        }

        const std::int32_t spread =
            (static_cast<std::int32_t>(max_x) - static_cast<std::int32_t>(min_x)) +
            (static_cast<std::int32_t>(max_y) - static_cast<std::int32_t>(min_y)) +
            (static_cast<std::int32_t>(max_z) - static_cast<std::int32_t>(min_z));

        return {spread, energy};
    }

    std::array<AccelSample, WindowSize> window_{};
    std::array<Neuron, 3> neurons_{};
    std::size_t index_{0};
    std::size_t count_{0};
    Features last_features_{};
    std::array<std::int32_t, 3> last_scores_{};
};
