#include "motion_detector.hpp"
#include "ring_buffer.hpp"

#include <array>
#include <cassert>
#include <cstddef>
#include <iostream>

const char* stav_na_text(MotionState stav) {
    switch (stav) {
        case MotionState::Unknown: return "ZBIERAM DATA";
        case MotionState::Still:   return "POKOJ";
        case MotionState::Moving:  return "POHYB";
    }
    return "NEZNAME";
}

int main() {
    // 1. cast: automaticke kontroly spravania detektora
    MotionDetector<8> detector(150);

    for (int i = 0; i < 7; ++i) {
        assert(detector.update({0, 0, 1000}) == MotionState::Unknown);
    }

    assert(detector.update({2, -3, 1004}) == MotionState::Still);
    assert(detector.last_score() == 9);

    assert(detector.update({450, -300, 1200}) == MotionState::Moving);
    assert(detector.last_score() > 150);

    // Aj naklonena doska (gravitacia v osi X namiesto Z) musi byt POKOJ
    const std::array<AccelSample, 8> naklonena_doska{{
        {1000, 0, 0}, {1002, -2, 1}, {998, 3, -1}, {1001, 1, 2},
        {999, -1, 0}, {1000, 2, -2}, {1003, 0, 1}, {997, -3, 0}
    }};
    MotionState posledny_stav = MotionState::Unknown;
    for (const AccelSample& v : naklonena_doska) {
        posledny_stav = detector.update(v);
    }
    assert(posledny_stav == MotionState::Still);
    assert(detector.last_score() == 16);

    // 2. cast: simulacia toku dat cez nas kolotoc (RingBuffer -> MotionDetector)
    RingBuffer<AccelSample, 16> rb;
    MotionDetector<8> sim_detector(150);

    const std::array<AccelSample, 22> simulacia{{
        // 8 merani: pokoj na stole
        {0, 0, 1000}, {2, -1, 1003}, {-1, 2, 998}, {1, 0, 1001},
        {-2, 1, 999}, {0, -2, 1002}, {3, 1, 997}, {-1, -1, 1000},
        // 4 merania: zatrasenie doskou
        {350, -200, 1300}, {-420, 310, 720}, {510, -280, 1450}, {-300, 190, 810},
        // 10 merani: doska sa znova upokoji
        {1, 0, 1001}, {0, 2, 999}, {-2, -1, 1000}, {2, 1, 998},
        {0, -2, 1002}, {-1, 1, 1000}, {1, 0, 999}, {-1, -1, 1001},
        {2, 0, 1000}, {0, 1, 999}
    }};

    for (std::size_t i = 0; i < simulacia.size(); ++i) {
        assert(rb.push(simulacia[i]));
        AccelSample vzorka{};
        assert(rb.pop(vzorka));

        const MotionState stav = sim_detector.update(vzorka);
        std::cout << "Krok " << (i + 1)
                  << " | skore=" << sim_detector.last_score()
                  << " | stav=" << stav_na_text(stav) << '\n';
    }

    assert(rb.empty());
    // 3. cast: extremne hodnoty int16_t (-32768 / 32767) bez overflow
    constexpr std::int16_t kMin16 = -32768;
    constexpr std::int16_t kMax16 = 32767;
    MotionDetector<8> extreme_detector(150);
    MotionState ext_state = MotionState::Unknown;

    for (int i = 0; i < 8; ++i) {
        ext_state = extreme_detector.update({kMin16, kMin16, kMin16});
    }
    assert(ext_state == MotionState::Still);
    assert(extreme_detector.last_score() == 0);

    extreme_detector.reset();
    for (int i = 0; i < 8; ++i) {
        ext_state = extreme_detector.update({kMax16, kMax16, kMax16});
    }
    assert(ext_state == MotionState::Still);
    assert(extreme_detector.last_score() == 0);

    extreme_detector.reset();
    for (int i = 0; i < 8; ++i) {
        const std::int16_t val = (i % 2 == 0) ? kMin16 : kMax16;
        ext_state = extreme_detector.update({val, val, val});
    }
    assert(ext_state == MotionState::Moving);
    assert(extreme_detector.last_score() == 196605);

    std::cout << "Test detektora pohybu presiel!\n";
    return 0;
}
