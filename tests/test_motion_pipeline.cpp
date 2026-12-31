#include "motion_pipeline.hpp"

#include <array>
#include <cassert>
#include <cstddef>
#include <iostream>

const char* trieda_na_text(MotionClass trieda) {
    switch (trieda) {
        case MotionClass::Unknown: return "ZBIERAM DATA";
        case MotionClass::Still:   return "POKOJ";
        case MotionClass::Tap:     return "KLOPNUTIE";
        case MotionClass::Shake:   return "TRASENIE";
    }
    return "NEZNAME";
}

int main() {
    StateDebouncer debouncer(3);
    assert(debouncer.state() == MotionClass::Unknown);
    assert(debouncer.update(MotionClass::Unknown) == MotionClass::Unknown);
    assert(debouncer.update(MotionClass::Still) == MotionClass::Unknown);
    assert(debouncer.update(MotionClass::Still) == MotionClass::Unknown);
    assert(debouncer.update(MotionClass::Still) == MotionClass::Still);

    assert(debouncer.update(MotionClass::Tap) == MotionClass::Still);
    assert(debouncer.update(MotionClass::Still) == MotionClass::Still);
    assert(debouncer.update(MotionClass::Tap) == MotionClass::Still);
    assert(debouncer.update(MotionClass::Tap) == MotionClass::Still);
    assert(debouncer.update(MotionClass::Shake) == MotionClass::Still);
    assert(debouncer.update(MotionClass::Shake) == MotionClass::Still);
    assert(debouncer.update(MotionClass::Shake) == MotionClass::Shake);

    assert(debouncer.update(MotionClass::Tap) == MotionClass::Shake);
    assert(debouncer.update(MotionClass::Unknown) == MotionClass::Shake);
    assert(debouncer.update(MotionClass::Tap) == MotionClass::Shake);
    assert(debouncer.update(MotionClass::Tap) == MotionClass::Shake);
    assert(debouncer.update(MotionClass::Tap) == MotionClass::Tap);

    StateDebouncer instant(0);
    assert(instant.update(MotionClass::Still) == MotionClass::Still);

    MotionPipeline<16, 8> pipeline(150, 3);
    PipelineResult res{};
    assert(!pipeline.process_next(res));

    const auto push_and_step = [&](const AccelSample& s, std::size_t step, const char* phase) {
        assert(pipeline.push_sample(s));
        assert(pipeline.process_next(res));
        std::cout << phase << " #" << step
                  << " | raw=" << trieda_na_text(res.raw_class)
                  << " | stable=" << trieda_na_text(res.stable_class) << '\n';
    };

    for (std::size_t i = 0; i < 10; ++i) {
        push_and_step({0, 0, 1000}, i + 1, "Pokoj");
    }
    assert(res.motion == MotionState::Still);
    assert(res.stable_class == MotionClass::Still);

    bool saw_tap = false;
    const std::array<AccelSample, 12> tap_seq{{
        {50, -30, 1500}, {0, 0, 1000}, {0, 0, 1000}, {0, 0, 1000},
        {0, 0, 1000}, {0, 0, 1000}, {0, 0, 1000}, {0, 0, 1000},
        {0, 0, 1000}, {0, 0, 1000}, {0, 0, 1000}, {0, 0, 1000}
    }};
    for (std::size_t i = 0; i < tap_seq.size(); ++i) {
        push_and_step(tap_seq[i], i + 1, "Klop");
        if (res.stable_class == MotionClass::Tap) {
            saw_tap = true;
        }
    }
    assert(saw_tap);
    assert(res.stable_class == MotionClass::Still);

    bool saw_shake = false;
    const std::array<AccelSample, 8> shake_seq{{
        {350, -200, 1300}, {-420, 310, 720}, {510, -280, 1450}, {-300, 190, 810},
        {400, -250, 1380}, {-380, 290, 750}, {450, -310, 1400}, {-320, 220, 790}
    }};
    for (std::size_t i = 0; i < shake_seq.size(); ++i) {
        push_and_step(shake_seq[i], i + 1, "Tras");
        if (res.stable_class == MotionClass::Shake) {
            saw_shake = true;
        }
    }
    assert(saw_shake);

    for (std::size_t i = 0; i < 12; ++i) {
        push_and_step({0, 0, 1000}, i + 1, "Doznieva");
    }
    assert(res.motion == MotionState::Still);
    assert(res.stable_class == MotionClass::Still);

    assert(pipeline.push_sample({1, 2, 3}));
    pipeline.reset();
    assert(pipeline.empty());
    assert(pipeline.stable_class() == MotionClass::Unknown);
    assert(!pipeline.process_next(res));

    std::cout << "Test MotionPipeline presiel!\n";
    return 0;
}
