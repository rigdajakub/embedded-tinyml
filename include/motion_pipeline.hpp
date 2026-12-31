#pragma once

#include "motion_detector.hpp"
#include "ring_buffer.hpp"
#include "tiny_classifier.hpp"

#include <array>
#include <cstddef>
#include <cstdint>

class StateDebouncer {
public:
    constexpr explicit StateDebouncer(std::uint8_t confirm_count = 3)
        : confirm_count_(confirm_count == 0 ? std::uint8_t{1} : confirm_count) {}

    MotionClass update(MotionClass raw) {
        if (raw == MotionClass::Unknown) {
            candidate_state_ = MotionClass::Unknown;
            candidate_count_ = 0;
            return stable_state_;
        }

        if (raw == stable_state_) {
            candidate_state_ = raw;
            candidate_count_ = 0;
            return stable_state_;
        }

        if (raw == candidate_state_) {
            if (candidate_count_ < confirm_count_) {
                candidate_count_ = static_cast<std::uint8_t>(candidate_count_ + 1U);
            }
        } else {
            candidate_state_ = raw;
            candidate_count_ = 1;
        }

        if (candidate_count_ >= confirm_count_) {
            stable_state_ = candidate_state_;
            candidate_count_ = 0;
        }

        return stable_state_;
    }

    MotionClass state() const { return stable_state_; }

    void reset() {
        stable_state_ = MotionClass::Unknown;
        candidate_state_ = MotionClass::Unknown;
        candidate_count_ = 0;
    }

private:
    MotionClass stable_state_{MotionClass::Unknown};
    MotionClass candidate_state_{MotionClass::Unknown};
    std::uint8_t confirm_count_{3};
    std::uint8_t candidate_count_{0};
};

struct PipelineResult {
    MotionState motion{MotionState::Unknown};
    MotionClass raw_class{MotionClass::Unknown};
    MotionClass stable_class{MotionClass::Unknown};
    Features features{};
    std::array<std::int32_t, 3> scores{};
};

template <std::size_t BufferSize = 16, std::size_t WindowSize = 8>
class MotionPipeline {
public:
    explicit MotionPipeline(
        std::int32_t motion_threshold = 150,
        std::uint8_t confirm_count = 3,
        const std::array<Neuron, 3>& neurons = TinyClassifier<WindowSize>::kDefaultNeurons)
        : detector_(motion_threshold),
          classifier_(neurons),
          debouncer_(confirm_count) {}

    bool push_sample(const AccelSample& sample) {
        return buffer_.push(sample);
    }

    bool process_next(PipelineResult& out) {
        AccelSample sample{};
        if (!buffer_.pop(sample)) {
            return false;
        }

        out.motion = detector_.update(sample);
        out.raw_class = classifier_.update(sample);
        out.stable_class = debouncer_.update(out.raw_class);
        out.features = classifier_.last_features();
        out.scores = classifier_.last_scores();
        return true;
    }

    bool empty() const { return buffer_.empty(); }
    MotionClass stable_class() const { return debouncer_.state(); }

    void reset() {
        AccelSample discarded{};
        while (buffer_.pop(discarded)) {}
        detector_.reset();
        classifier_.reset();
        debouncer_.reset();
    }

private:
    RingBuffer<AccelSample, BufferSize> buffer_{};
    MotionDetector<WindowSize> detector_;
    TinyClassifier<WindowSize> classifier_;
    StateDebouncer debouncer_;
};
