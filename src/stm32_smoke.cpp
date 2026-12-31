#include "motion_detector.hpp"
#include "motion_pipeline.hpp"
#include "ring_buffer.hpp"
#include "tiny_classifier.hpp"

RingBuffer<AccelSample, 16> g_sensor_buffer;
MotionDetector<8> g_detector(150);
TinyClassifier<8> g_classifier;
MotionPipeline<16, 8> g_pipeline(150, 3);

MotionState stm32_smoke_test(const AccelSample& sample) {
    g_sensor_buffer.push(sample);
    AccelSample out{};
    if (g_sensor_buffer.pop(out)) {
        return g_detector.update(out);
    }
    return MotionState::Unknown;
}

MotionClass stm32_classify_test(const AccelSample& sample) {
    g_sensor_buffer.push(sample);
    AccelSample out{};
    if (g_sensor_buffer.pop(out)) {
        return g_classifier.update(out);
    }
    return MotionClass::Unknown;
}

PipelineResult stm32_pipeline_test(const AccelSample& sample) {
    PipelineResult res{};
    g_pipeline.push_sample(sample);
    g_pipeline.process_next(res);
    return res;
}
