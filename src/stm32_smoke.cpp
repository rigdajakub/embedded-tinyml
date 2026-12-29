#include "ring_buffer.hpp"

RingBuffer<int, 64> g_buffer;

int stm32_smoke_test() {
    g_buffer.push(42);
    int hodnota = 0;
    g_buffer.pop(hodnota);
    return hodnota;
}
