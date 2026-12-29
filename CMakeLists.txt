cmake_minimum_required(VERSION 3.16)
project(embedded_tinyml LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

option(ENABLE_SANITIZERS "Zapnut ASan a UBSan pre PC build" ON)

find_package(Threads REQUIRED)

add_executable(test_ring_buffer
    tests/test_ring_buffer.cpp
)

target_include_directories(test_ring_buffer PRIVATE include)
target_link_libraries(test_ring_buffer PRIVATE Threads::Threads)

target_compile_options(test_ring_buffer PRIVATE
    -Wall -Wextra -Wpedantic -Wconversion -Wshadow
    -fno-exceptions -fno-rtti
)

if(ENABLE_SANITIZERS)
    target_compile_options(test_ring_buffer PRIVATE -fsanitize=address,undefined -g -O1)
    target_link_options(test_ring_buffer PRIVATE -fsanitize=address,undefined)
endif()
