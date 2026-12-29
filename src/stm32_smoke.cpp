#include "motion_detector.hpp"
#include "ring_buffer.hpp"

RingBuffer<AccelSample, 16> g_sensor_buffer;
MotionDetector<8> g_detector(150);

MotionState stm32_smoke_test(const AccelSample& sample) {
    g_sensor_buffer.push(sample);
    AccelSample out{};
    if (g_sensor_buffer.pop(out)) {
        return g_detector.update(out);
    }
    return MotionState::Unknown;
}
