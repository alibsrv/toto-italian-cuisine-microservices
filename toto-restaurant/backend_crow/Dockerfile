FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
WORKDIR /app

# Build toolchain + standalone Asio (Crow's HTTP engine depends on it).
# crow_all.h is vendored in include/, so no download is needed — this builds
# fully offline.
RUN apt-get update && apt-get install -y \
    build-essential \
    cmake \
    libasio-dev \
    && rm -rf /var/lib/apt/lists/*

COPY . .

# Configure and compile with CMake into the toto_crow binary.
RUN cmake -B build && cmake --build build -j

EXPOSE 9000

CMD ["./build/toto_crow"]
