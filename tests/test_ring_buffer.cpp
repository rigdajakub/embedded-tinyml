#include "ring_buffer.hpp"

#include <cassert>
#include <iostream>
#include <thread>

int main() {
    // 1. cast: obycajne testy s jednym pomocnikom
    RingBuffer<int, 4> rb;
    int hodnota = 0;

    assert(rb.empty());
    assert(!rb.full());
    assert(rb.size() == 0);
    assert(!rb.pop(hodnota));

    assert(rb.push(10));
    assert(rb.push(20));
    assert(rb.push(30));
    assert(rb.push(40));
    assert(rb.full());
    assert(rb.size() == 4);
    assert(!rb.push(50));

    assert(rb.pop(hodnota) && hodnota == 10);
    assert(rb.pop(hodnota) && hodnota == 20);
    assert(rb.pop(hodnota) && hodnota == 30);
    assert(rb.pop(hodnota) && hodnota == 40);
    assert(rb.empty());

    assert(rb.push(1));
    assert(rb.push(2));
    assert(rb.push(3));
    assert(rb.pop(hodnota) && hodnota == 1);
    assert(rb.pop(hodnota) && hodnota == 2);
    assert(rb.push(4));
    assert(rb.push(5));
    assert(rb.push(6));
    assert(rb.full());
    assert(rb.pop(hodnota) && hodnota == 3);
    assert(rb.pop(hodnota) && hodnota == 4);
    assert(rb.pop(hodnota) && hodnota == 5);
    assert(rb.pop(hodnota) && hodnota == 6);
    assert(rb.empty());

    // 2. cast: dvaja pomocnici naraz na vacsom kolotoci (64 kosikov)
    RingBuffer<int, 64> velky_rb;
    constexpr int kPocetCisel = 100000;

    // Prvy pomocnik iba vklada cisla: 0 az 99 999
    std::thread vkladac([&velky_rb]() {
        for (int i = 0; i < kPocetCisel; ++i) {
            while (!velky_rb.push(i)) {
                std::this_thread::yield();
            }
        }
    });

    // Druhy pomocnik iba vybera a kontroluje poradie
    std::thread vyberac([&velky_rb]() {
        int cislo = 0;
        for (int i = 0; i < kPocetCisel; ++i) {
            while (!velky_rb.pop(cislo)) {
                std::this_thread::yield();
            }
            assert(cislo == i);
        }
    });

    // Pockame, kym obaja dokoncia pracu
    vkladac.join();
    vyberac.join();

    assert(velky_rb.empty());

    std::cout << "Vsetky testy (aj s 2 pomocnikmi naraz) presli!\n";
    return 0;
}
