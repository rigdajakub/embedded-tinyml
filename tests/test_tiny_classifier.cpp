#include "ring_buffer.hpp"
#include "tiny_classifier.hpp"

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
    TinyClassifier<8> clf;

    // 1. POKOJ (rovno)
    for (int i = 0; i < 7; ++i) {
        assert(clf.update({0, 0, 1000}) == MotionClass::Unknown);
    }
    assert(clf.update({2, -3, 1004}) == MotionClass::Still);
    assert(clf.last_scores()[0] > clf.last_scores()[1]);
    assert(clf.last_scores()[0] > clf.last_scores()[2]);

    // 2. POKOJ (naklonena doska)
    clf.reset();
    const std::array<AccelSample, 8> naklonena{{
        {1000, 0, 0}, {1002, -2, 1}, {998, 3, -1}, {1001, 1, 2},
        {999, -1, 0}, {1000, 2, -2}, {1003, 0, 1}, {997, -3, 0}
    }};
    MotionClass stav = MotionClass::Unknown;
    for (const AccelSample& s : naklonena) { stav = clf.update(s); }
    assert(stav == MotionClass::Still);

    // 3. KLOPNUTIE (jeden ostry naraz)
    clf.reset();
    const std::array<AccelSample, 8> klopnutie{{
        {0, 0, 1000}, {0, 0, 1000}, {0, 0, 1000}, {50, -30, 1500},
        {0, 0, 1000}, {0, 0, 1000}, {0, 0, 1000}, {0, 0, 1000}
    }};
    for (const AccelSample& s : klopnutie) { stav = clf.update(s); }
    assert(stav == MotionClass::Tap);
    assert(clf.last_scores()[1] > clf.last_scores()[0]);
    assert(clf.last_scores()[1] > clf.last_scores()[2]);

    // 4. TRASENIE (opakovany pohyb)
    clf.reset();
    const std::array<AccelSample, 8> trasenie{{
        {350, -200, 1300}, {-420, 310, 720}, {510, -280, 1450}, {-300, 190, 810},
        {400, -250, 1380}, {-380, 290, 750}, {450, -310, 1400}, {-320, 220, 790}
    }};
    for (const AccelSample& s : trasenie) { stav = clf.update(s); }
    assert(stav == MotionClass::Shake);
    assert(clf.last_scores()[2] > clf.last_scores()[1]);
    assert(clf.last_scores()[2] > clf.last_scores()[0]);

    // 5. Simulacia cez RingBuffer: pokoj -> klopnutie -> trasenie
    RingBuffer<AccelSample, 16> rb;
    TinyClassifier<8> sim;
    const std::array<AccelSample, 18> data{{
        {0, 0, 1000}, {2, -1, 1003}, {-1, 2, 998}, {1, 0, 1001},
        {-2, 1, 999}, {0, -2, 1002}, {3, 1, 997}, {-1, -1, 1000},
        {50, -30, 1500}, {0, 0, 1000},
        {350, -200, 1300}, {-420, 310, 720}, {510, -280, 1450}, {-300, 190, 810},
        {400, -250, 1380}, {-380, 290, 750}, {450, -310, 1400}, {-320, 220, 790}
    }};

    for (std::size_t i = 0; i < data.size(); ++i) {
        assert(rb.push(data[i]));
        AccelSample v{};
        assert(rb.pop(v));
        const MotionClass out = sim.update(v);
        const Features& f = sim.last_features();
        const auto& sc = sim.last_scores();
        std::cout << "Krok " << (i + 1)
                  << " | spread=" << f.spread << " energy=" << f.energy
                  << " | sc=[" << sc[0] << "," << sc[1] << "," << sc[2] << "]"
                  << " | " << trieda_na_text(out) << '\n';
        if (i == 7)  { assert(out == MotionClass::Still); }
        if (i == 8)  { assert(out == MotionClass::Tap); }
        if (i == 17) { assert(out == MotionClass::Shake); }
    }

    // 6. Extremne hodnoty int16_t (-32768 / 32767) bez overflow
    constexpr std::int16_t kMin16 = -32768;
    constexpr std::int16_t kMax16 = 32767;

    clf.reset();
    for (int i = 0; i < 8; ++i) {
        stav = clf.update({kMin16, kMin16, kMin16});
    }
    assert(stav == MotionClass::Still);
    assert(clf.last_features().spread == 0);
    assert(clf.last_features().energy == 0);

    clf.reset();
    for (int i = 0; i < 8; ++i) {
        stav = clf.update({kMax16, kMax16, kMax16});
    }
    assert(stav == MotionClass::Still);
    assert(clf.last_features().spread == 0);
    assert(clf.last_features().energy == 0);

    clf.reset();
    for (int i = 0; i < 8; ++i) {
        const std::int16_t val = (i % 2 == 0) ? kMin16 : kMax16;
        stav = clf.update({val, val, val});
    }
    assert(stav == MotionClass::Shake);
    assert(clf.last_features().spread == 196605);
    assert(clf.last_features().energy == 1376235);
    assert(clf.last_scores()[0] == -21768155);
    assert(clf.last_scores()[1] == 1386018);
    assert(clf.last_scores()[2] == 20185532);

    std::cout << "Test TinyClassifier presiel!\n";
    return 0;
}
