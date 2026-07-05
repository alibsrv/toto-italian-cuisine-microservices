# Build configuration for the Toto C++ (Crow) compute service.
cmake_minimum_required(VERSION 3.10)
project(TOTO_CROW)

# Crow uses modern C++ features (C++17 is enough).
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Header search paths. This is the important line: it adds include/ so the
# compiler finds BOTH crow_all.h and the vendored Asio headers you placed there.
include_directories(${CMAKE_CURRENT_SOURCE_DIR}/include)

# On Windows, Asio needs a target OS version defined or it only warns and
# assumes Windows 7. 0x0A00 = Windows 10. Harmless/ignored on Linux & macOS.
if (WIN32)
    add_definitions(-D_WIN32_WINNT=0x0A00)
endif()

# Build the executable from our single source file.
# NOTE: the name here (toto_crow) must match the Dockerfile's CMD
# ("./build/toto_crow"). If you rename it, update the Dockerfile too.
add_executable(toto_crow src/main.cpp)

# Crow's HTTP server needs a threading library (pthreads on Linux; a no-op on
# Windows/MSVC where threading is built in).
find_package(Threads REQUIRED)
target_link_libraries(toto_crow PRIVATE Threads::Threads)
