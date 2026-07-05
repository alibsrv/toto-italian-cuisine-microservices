// Toto Italian Cuisine - C++ (Crow) compute service.
//
// This is Backend Server #2. It does the CPU-bound work the Python side is
// not well suited to: assigning ready orders to drivers and planning each
// driver's delivery route. Django calls POST /optimize-route with the ready
// orders and available drivers; this service returns the assignment plan.
//
// Why C++ here: driver assignment + stop ordering is a small combinatorial
// (vehicle-routing / travelling-salesman) problem that runs repeatedly as
// orders come in, so it benefits from compiled, fast code.

#include "crow_all.h"

#include <cmath>
#include <cstdint>
#include <limits>
#include <string>
#include <vector>

namespace {

// Pi as an explicit constant. We don't use M_PI because it is a POSIX/GNU
// extension that some compilers (notably MSVC on Windows) don't define by
// default — defining it ourselves makes the build portable everywhere.
constexpr double kPi = 3.14159265358979323846;

struct Point {
    double lat = 0.0;
    double lng = 0.0;
};

struct Driver {
    std::int64_t id = 0;
    Point pos;
};

struct OrderStop {
    std::int64_t id = 0;
    Point pos;
};

// Great-circle distance between two coordinates, in kilometres.
double haversine_km(const Point& a, const Point& b) {
    constexpr double R = 6371.0;  // Earth radius, km
    const double to_rad = kPi / 180.0;
    const double dlat = (b.lat - a.lat) * to_rad;
    const double dlng = (b.lng - a.lng) * to_rad;
    const double s =
        std::sin(dlat / 2) * std::sin(dlat / 2) +
        std::cos(a.lat * to_rad) * std::cos(b.lat * to_rad) *
            std::sin(dlng / 2) * std::sin(dlng / 2);
    return 2 * R * std::asin(std::min(1.0, std::sqrt(s)));
}

// Assume an average delivery speed of 30 km/h -> minutes = km / 30 * 60.
int travel_minutes(double km) {
    return static_cast<int>(std::lround(km * 2.0));
}

// Safely read a numeric field from a JSON node, with a default fallback.
double read_num(const crow::json::rvalue& node, const char* key, double def) {
    if (!node.has(key)) return def;
    const auto& v = node[key];
    if (v.t() == crow::json::type::Number) return v.d();
    return def;
}

}  // namespace

int main() {
    crow::SimpleApp app;

    // GET /health - liveness probe.
    CROW_ROUTE(app, "/health")([]() {
        crow::json::wvalue response;
        response["status"] = "healthy";
        response["service"] = "Toto C++ (Crow) compute service";
        return crow::response(200, response);
    });

    // POST /optimize-route
    // Body: { "restaurant": {lat,lng},
    //         "drivers":   [ {id,lat,lng}, ... ],
    //         "orders":    [ {id,lat,lng}, ... ] }
    // Returns: { "assignments": [ {driver_id, stops:[orderId,...], eta_minutes}, ... ] }
    CROW_ROUTE(app, "/optimize-route").methods("POST"_method)
    ([](const crow::request& req) {
        auto body = crow::json::load(req.body);
        if (!body) {
            return crow::response(400, "invalid json");
        }

        Point restaurant;
        if (body.has("restaurant")) {
            restaurant.lat = read_num(body["restaurant"], "lat", 0.0);
            restaurant.lng = read_num(body["restaurant"], "lng", 0.0);
        }

        std::vector<Driver> drivers;
        if (body.has("drivers")) {
            for (const auto& d : body["drivers"]) {
                Driver drv;
                drv.id = d.has("id") ? d["id"].i() : 0;
                drv.pos.lat = read_num(d, "lat", restaurant.lat);
                drv.pos.lng = read_num(d, "lng", restaurant.lng);
                drivers.push_back(drv);
            }
        }

        std::vector<OrderStop> orders;
        if (body.has("orders")) {
            for (const auto& o : body["orders"]) {
                OrderStop stop;
                stop.id = o.has("id") ? o["id"].i() : 0;
                stop.pos.lat = read_num(o, "lat", restaurant.lat);
                stop.pos.lng = read_num(o, "lng", restaurant.lng);
                orders.push_back(stop);
            }
        }

        // Per-driver list of assigned order stops (index into `drivers`).
        std::vector<std::vector<OrderStop>> assigned(drivers.size());

        // Greedy assignment: each order goes to the nearest driver.
        for (const auto& stop : orders) {
            if (drivers.empty()) break;
            double best = std::numeric_limits<double>::max();
            size_t best_i = 0;
            for (size_t i = 0; i < drivers.size(); ++i) {
                const double dist = haversine_km(drivers[i].pos, stop.pos);
                if (dist < best) {
                    best = dist;
                    best_i = i;
                }
            }
            assigned[best_i].push_back(stop);
        }

        crow::json::wvalue result;
        std::vector<crow::json::wvalue> assignments;

        for (size_t i = 0; i < drivers.size(); ++i) {
            if (assigned[i].empty()) continue;

            // Nearest-neighbour route starting from the restaurant.
            std::vector<OrderStop> remaining = assigned[i];
            std::vector<std::int64_t> stop_ids;
            Point current = restaurant;
            double total_km = 0.0;

            while (!remaining.empty()) {
                double best = std::numeric_limits<double>::max();
                size_t best_j = 0;
                for (size_t j = 0; j < remaining.size(); ++j) {
                    const double dist = haversine_km(current, remaining[j].pos);
                    if (dist < best) {
                        best = dist;
                        best_j = j;
                    }
                }
                total_km += best;
                current = remaining[best_j].pos;
                stop_ids.push_back(remaining[best_j].id);
                remaining.erase(remaining.begin() + best_j);
            }

            crow::json::wvalue a;
            a["driver_id"] = drivers[i].id;
            a["eta_minutes"] = travel_minutes(total_km);
            std::vector<crow::json::wvalue> stops;
            for (std::int64_t id : stop_ids) {
                stops.push_back(crow::json::wvalue(id));
            }
            a["stops"] = std::move(stops);
            assignments.push_back(std::move(a));
        }

        result["assignments"] = std::move(assignments);
        return crow::response(200, result);
    });

    const uint16_t port = 9000;
    std::cout << "Starting Toto C++ (Crow) compute service on port " << port << "...\n";
    app.port(port).multithreaded().run();
}
