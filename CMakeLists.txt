cmake_minimum_required(VERSION 3.16)
project(embedded_tinyml LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

if(CMAKE_CROSSCOMPILING)
    add_library(stm32_core STATIC
        src/stm32_smoke.cpp
    )
    target_include_directories(stm32_core PUBLIC include)
    target_compile_options(stm32_core PRIVATE
        -mcpu=cortex-m33 -mthumb -O2 -fstack-usage
        -Wall -Wextra -Wpedantic -Wconversion -Wshadow
        -fno-exceptions -fno-rtti
    )
else()
    option(ENABLE_SANITIZERS "Zapnut ASan a UBSan pre PC build" ON)
    find_package(Threads REQUIRED)

    add_executable(test_ring_buffer tests/test_ring_buffer.cpp)
    target_include_directories(test_ring_buffer PRIVATE include)
    target_link_libraries(test_ring_buffer PRIVATE Threads::Threads)
    target_compile_options(test_ring_buffer PRIVATE
        -Wall -Wextra -Wpedantic -Wconversion -Wshadow
        -fno-exceptions -fno-rtti
    )

    add_executable(test_motion_detector tests/test_motion_detector.cpp)
    target_include_directories(test_motion_detector PRIVATE include)
    target_compile_options(test_motion_detector PRIVATE
        -Wall -Wextra -Wpedantic -Wconversion -Wshadow
        -fno-exceptions -fno-rtti
    )

    add_executable(test_tiny_classifier tests/test_tiny_classifier.cpp)
    target_include_directories(test_tiny_classifier PRIVATE include)
    target_compile_options(test_tiny_classifier PRIVATE
        -Wall -Wextra -Wpedantic -Wconversion -Wshadow
        -fno-exceptions -fno-rtti
    )

    add_executable(test_motion_pipeline tests/test_motion_pipeline.cpp)
    target_include_directories(test_motion_pipeline PRIVATE include)
    target_compile_options(test_motion_pipeline PRIVATE
        -Wall -Wextra -Wpedantic -Wconversion -Wshadow
        -fno-exceptions -fno-rtti
    )

    add_executable(parity_probe tests/parity_probe.cpp)
    target_include_directories(parity_probe PRIVATE include)
    target_compile_options(parity_probe PRIVATE
        -Wall -Wextra -Wpedantic -Wconversion -Wshadow
        -fno-exceptions -fno-rtti
    )

    if(ENABLE_SANITIZERS)
        foreach(t test_ring_buffer test_motion_detector test_tiny_classifier test_motion_pipeline parity_probe)
            target_compile_options(${t} PRIVATE -fsanitize=address,undefined -g -O1)
            target_link_options(${t} PRIVATE -fsanitize=address,undefined)
        endforeach()
    endif()
endif()
