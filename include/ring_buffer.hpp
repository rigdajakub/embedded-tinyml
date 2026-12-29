#pragma once

#include <array>
#include <cstddef>

template <typename T, std::size_t Capacity>
class RingBuffer {
    static_assert(Capacity >= 2 && (Capacity & (Capacity - 1)) == 0,
                  "Capacity musi byt mocnina dvojky (2, 4, 8, 16, ...)");

public:
    bool push(const T& item) {
        if (full()) {
            return false;
        }
        buffer_[head_ & kMask] = item;
        ++head_;
        return true;
    }

    bool pop(T& out) {
        if (empty()) {
            return false;
        }
        out = buffer_[tail_ & kMask];
        ++tail_;
        return true;
    }

    bool empty() const {
        return head_ == tail_;
    }

    bool full() const {
        return size() == Capacity;
    }

    std::size_t size() const {
        return head_ - tail_;
    }

    constexpr std::size_t capacity() const { return Capacity; }

private:
    static constexpr std::size_t kMask = Capacity - 1;
    std::array<T, Capacity> buffer_{};
    std::size_t head_{0}; // zapisuje producent (write index)
    std::size_t tail_{0}; // cita konzument (read index)
};
