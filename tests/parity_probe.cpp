#include "tiny_classifier.hpp"

#include <cinttypes>
#include <cstdint>
#include <cstdio>

namespace {

int class_to_int(MotionClass c) {
    switch (c) {
        case MotionClass::Still: return 0;
        case MotionClass::Tap: return 1;
        case MotionClass::Shake: return 2;
        case MotionClass::Unknown: return -1;
    }
    return -1;
}

}  // namespace

int main() {
    TinyClassifier<8> clf;
    int x = 0;
    int y = 0;
    int z = 0;

    while (std::scanf("%d,%d,%d", &x, &y, &z) == 3) {
        if (x < -32768 || x > 32767 ||
            y < -32768 || y > 32767 ||
            z < -32768 || z > 32767) {
            std::fprintf(stderr, "CHYBA: vzorka mimo int16_t (%d,%d,%d)\n", x, y, z);
            return 2;
        }

        const AccelSample sample{
            static_cast<std::int16_t>(x),
            static_cast<std::int16_t>(y),
            static_cast<std::int16_t>(z)
        };
        const MotionClass cls = clf.update(sample);
        if (cls == MotionClass::Unknown) {
            continue;
        }

        const Features& f = clf.last_features();
        const std::array<std::int32_t, 3>& sc = clf.last_scores();
        std::printf("%" PRId32 ",%" PRId32 ",%" PRId32 ",%" PRId32 ",%" PRId32 ",%d\n",
                    f.spread, f.energy, sc[0], sc[1], sc[2], class_to_int(cls));
    }

    return 0;
}
