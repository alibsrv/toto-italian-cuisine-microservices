# backend_crow — C++ (Crow) compute service

This is the C++ backend server. It uses the [Crow](https://github.com/CrowCpp/Crow)
header-only microframework to expose a small JSON REST API and does the
CPU-bound delivery-routing work for the platform.

## The two files that matter

Crow is header-only, so the whole service is really just two source files:

1. `src/main.cpp`         — your code (the endpoints and the routing algorithm).
2. `include/crow_all.h`   — the Crow framework itself, a single vendored header.

`CMakeLists.txt` (the build recipe) and `Dockerfile` (the container) exist only
to compile those two into a binary. `crow_all.h` is committed to the repo, so
the build needs no internet and works offline.

## Endpoints

| Method | Path              | Purpose                                             |
| ------ | ----------------- | --------------------------------------------------- |
| GET    | `/health`         | Liveness probe.                                     |
| POST   | `/optimize-route` | Assign ready orders to drivers and plan each route. |

`/optimize-route` request body:

```json
{
  "restaurant": { "lat": 51.3459, "lng": 12.4106 },
  "drivers": [ { "id": 1, "lat": 51.35, "lng": 12.42 } ],
  "orders":  [ { "id": 10, "lat": 51.34, "lng": 12.40 } ]
}
```

Response:

```json
{ "assignments": [ { "driver_id": 1, "stops": [10], "eta_minutes": 6 } ] }
```

## How it builds

`Dockerfile` installs a C++ toolchain (`build-essential`, `cmake`) plus
standalone Asio (`libasio-dev`), then CMake compiles `src/main.cpp` against the
vendored `include/crow_all.h` into the `toto_crow` binary, listening on port 9000.

## Building without Docker (optional)

You need a C++17 compiler, CMake, and Asio headers.

```bash
# Ubuntu/Debian: sudo apt-get install build-essential cmake libasio-dev
cmake -B build && cmake --build build
./build/toto_crow
```

On Windows, building inside Docker (the default) avoids installing a C++
toolchain and Asio by hand.

## Updating Crow (optional)

The vendored header was generated from the Crow source with its bundled script:

```bash
git clone https://github.com/CrowCpp/Crow.git
python3 Crow/scripts/merge_all.py Crow/include crow_all.h
```
