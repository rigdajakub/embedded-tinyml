cmake_minimum_required(VERSION 3.16)
project(embedded_tinyml LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

if(CMAKE_CROSSCOMPILING)
    # Build pre cip STM32 (Cortex-M33) - len cisty kod bez PC kniznic
    add_library(stm32_core STATIC
        src/stm32_smoke.cpp
    )

    target_include_directories(stm32_core PUBLIC include)

    target_compile_options(stm32_core PRIVATE
        -mcpu=cortex-m33 -mthumb -O2
        -Wall -Wextra -Wpedantic -Wconversion -Wshadow
        -fno-exceptions -fno-rtti
    )
else()
    # Build pre PC - testy a strazne kontroly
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

    add_executable(test_motion_detector
        tests/test_motion_detector.cpp
    )
    target_include_directories(test_motion_detector PRIVATE include)
    target_compile_options(test_motion_detector PRIVATE
        -Wall -Wextra -Wpedantic -Wconversion -Wshadow
        -fno-exceptions -fno-rtti
    )

    if(ENABLE_SANITIZERS)
        target_compile_options(test_ring_buffer PRIVATE -fsanitize=address,undefined -g -O1)
        target_link_options(test_ring_buffer PRIVATE -fsanitize=address,undefined)
        target_compile_options(test_motion_detector PRIVATE -fsanitize=address,undefined -g -O1)
        target_link_options(test_motion_detector PRIVATE -fsanitize=address,undefined)
    endif()
endif()
