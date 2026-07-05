# Toto Italian Cuisine (TIC) — Distributed Restaurant Ordering Platform

A custom online ordering, delivery, and dine-in platform for a single
restaurant, built as a distributed microservice application. It replaces a
third-party delivery platform (à la Lieferando) — and its fees — with software
Toto owns end to end.

This repository is the software deliverable for the **LZPMPC005L Individual
Project** (Restaurant Management topic).

## Features at a glance

- **Customers:** browse/search the menu, exclude ingredients per dish, cart
  with quantities, checkout with simulated card or cash payment, loyalty
  points (earn + redeem), live order tracking, order history with one-click
  reorder, dine-in table reservations with a 15-minute hold, profile
  management (edit data, change password, delete account with GDPR-style
  anonymisation).
- **Manager:** full menu CRUD from the UI, order acceptance, all staff views.
- **Chefs:** kitchen ticket queue and a *virtual kitchen* — the ingredient
  stockpile with low-stock flags, editable per-dish recipes, and live
  "portions possible" per dish (orders draw ingredients down automatically).
- **Drivers:** delivery queue; routes and driver assignment are computed by
  the C++ optimisation service.

## Architecture

The system is five independent services on one Docker network. The browser only
ever talks to the **gateway**, which hides the internal topology and forwards
each request to the right backend.

```
                        ┌─────────────────────── Docker network ───────────────────────┐
   Browser  ──HTTP──►   │  Gateway (Django)  ──►  Backend (Django)  ──►  PostgreSQL      │
   (React UI)           │   :8000  proxy         :8001  CRUD + ORM       :5432           │
                        │       │                                                        │
                        │       └──►  Crow service (C++)  :9000   (route optimisation)   │
                        └────────────────────────────────────────────────────────────────┘
```

| Service          | Tech                     | Role                                                | Port (host) |
| ---------------- | ------------------------ | --------------------------------------------------- | ----------- |
| `frontend`       | React + TypeScript (Vite)| User interface                                      | 3000        |
| `gateway`        | Django (Python)          | Stateless API gateway / reverse proxy               | 8000        |
| `backend_django` | Django + DRF (Python)    | Business logic, CRUD, owns the database             | 8001        |
| `backend_crow`   | C++ (Crow framework)     | Delivery route optimisation (CPU-bound compute)     | 9000        |
| `db`             | PostgreSQL 16            | Persistent storage                                  | 5432        |

**Three languages** (Python, C++, TypeScript), **two backend servers** plus a
gateway, a frontend, and a database — as required by the brief.

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and Docker Compose
  (Docker Desktop on Windows/Mac includes both).
- Internet access for the first build (Docker pulls base images and
  pip/npm/apt packages).

That's it. You do **not** need Python, Node, a C++ compiler, or PostgreSQL
installed on your machine — everything runs inside containers.

## Dependencies & versions

All dependencies are installed automatically during `docker compose up --build`.

| Service | Runtime (Docker base image) | Main dependencies |
| --- | --- | --- |
| `backend_django` | Python 3.11 (`python:3.11-slim`) | Django ≥4.2,<6.0 · djangorestframework ≥3.14 · psycopg2-binary ≥2.9 · requests ≥2.31 · python-dotenv ≥1.0 |
| `gateway` | Python 3.11 (`python:3.11-slim`) | Django ≥4.2,<6.0 · django-cors-headers ≥4.0 · requests ≥2.31 · python-dotenv ≥1.0 |
| `backend_crow` | Ubuntu 22.04 (`ubuntu:22.04`) with GCC + CMake | Crow C++ microframework (single header, vendored in `include/crow_all.h`) · standalone ASIO (`libasio-dev`) |
| `frontend` | Node 18 (`node:18-alpine`) | React 18.3 · React-DOM 18.3 · Vite 5.4 · TypeScript 5.5 |
| `db` | PostgreSQL 16 (`postgres:16`) | — |

Exact pinned versions are listed in `backend_django/requirements.txt`,
`gateway/requirements.txt`, and `frontend/package.json`.

**Third-party software/services:** none at runtime — payments are simulated
in-app (no payment provider), and route optimisation is our own C++ service.
The only external downloads happen at build time (Docker base images and
pip/npm/apt packages); the Crow header itself is vendored in the repo, so the
C++ service builds offline.

## Running the whole stack

From the `devops/` folder:

```bash
cd devops
cp .env.example .env        # first time only
docker compose up --build
```

The first build takes a few minutes (compiling the C++ service, installing
dependencies). When it finishes, open:

- **App (start here):** http://localhost:3000
- Gateway health: http://localhost:8000/health/
- Backend API root (via gateway): http://localhost:8000/api/menu-items/
- C++ service health (via gateway): http://localhost:8000/api/crow/health
- Django admin: http://localhost:8001/admin/ — login `admin` / `admin123`

To stop: `Ctrl+C`, then `docker compose down`. To wipe the database too:
`docker compose down -v`.

> On older Docker versions the command is `docker-compose` (with a hyphen).

## Demo accounts (created by the seed)

| Login (email)       | Password     | Role    | Sees                                  |
| ------------------- | ------------ | ------- | ------------------------------------- |
| `admin@toto.local`  | `admin123`   | manager | everything (+ Django admin at :8001)  |
| `chef@toto.local`   | `chef1234`   | chef    | Kitchen + Stockpile (virtual kitchen) |
| `driver@toto.local` | `driver1234` | driver  | Deliveries                            |

Customers register themselves via **Log in / Sign up**.

## Testing the main features (user manual)

Everything below is reachable from the UI at **http://localhost:3000**.

1. **Browse the menu (READ).** Search dishes/ingredients, filter by category
   chips. The header shows a live status line confirming the Django backend
   and the C++ Crow service are both reachable through the gateway.
2. **Cart & checkout.** Click **Add to cart** on any dish (optionally untick
   ingredients to exclude), repeat for more dishes, then open the floating
   **🛒 Cart** button: adjust quantities, **Checkout**, and pay (cash on
   delivery, or the simulated card — any number works, one ending `0002` is
   declined). Loyalty points can be redeemed as a discount.
3. **Dine in (reserve a table).** Log in → **Dine in** → pick date, guests and
   a free slot → **Reserve**. The table is held for **15 minutes** (live
   countdown); **Confirm** it in time or the hold expires and the slot frees
   itself. Staff can mark arrived parties as seated.
4. **Virtual kitchen (chef).** Log in as the chef → **Stockpile**: every
   ingredient with level bars and low-stock flags, plus every dish's recipe —
   how many portions the ingredients allow and which one runs out first.
   Recipes are editable in place (**+ connect ingredient** / ✕), and shared
   ingredients (dough, mozzarella…) link many dishes to the same stock.
   Placing an order spends all of the dish's connected ingredients
   automatically; the −/+ buttons restock. Customers can change their
   password under **My profile**.
5. **Manage dishes (manager).** **Add:** fill in name + price and click **Add
   dish**. **Edit:** click **✎ Edit** on a card — every field (name, category,
   price, description, excludable ingredients, stock, availability) is
   editable. **Delete:** click **Delete**.
6. **Order history & reorder.** **My orders** lists every past order with
   date, items, exclusions, payment and a live status tracker. Delivered or
   cancelled orders have a **↺ Reorder** button that refills the cart at
   current menu prices.
7. **Place an order + see totals computed server-side.** The order API accepts
   nested line items and computes the subtotal/total from the live menu:
   ```bash
   curl -X POST http://localhost:8000/api/orders/ \
     -H "Content-Type: application/json" \
     -d '{"customer_name":"Mario","address":"Leipzig","delivery_fee":"2.50",
          "lat":51.34,"lng":12.40,
          "items":[{"menu_item":1,"qty":2},{"menu_item":6,"qty":1}]}'
   ```
8. **Drive the order lifecycle + trigger the C++ optimiser.** Accept the order,
   then mark it ready — marking ready calls the Crow service to assign a driver
   and plan a route, and stores the result as a Delivery:
   ```bash
   curl -X POST http://localhost:8000/api/orders/1/accept/ \
        -H "Content-Type: application/json" -d '{"prep_minutes":25}'
   curl -X POST http://localhost:8000/api/orders/1/ready/
   ```
9. **Call the C++ optimiser directly** (to see the raw assignment plan):
   ```bash
   curl -X POST http://localhost:8000/api/crow/optimize-route \
     -H "Content-Type: application/json" \
     -d '{"restaurant":{"lat":51.3459,"lng":12.4106},
          "drivers":[{"id":1,"lat":51.35,"lng":12.42},{"id":2,"lat":51.34,"lng":12.39}],
          "orders":[{"id":10,"lat":51.33,"lng":12.40},{"id":11,"lat":51.36,"lng":12.41}]}'
   ```

## API summary

Through the gateway (`http://localhost:8000`):

| Method(s)                     | Path                          | Description                         |
| ----------------------------- | ----------------------------- | ----------------------------------- |
| GET/POST/PATCH/DELETE         | `/api/menu-items/`            | Menu CRUD                           |
| GET/POST/PATCH/DELETE         | `/api/categories/`            | Category CRUD                       |
| GET/POST/PATCH/DELETE         | `/api/orders/`                | Order CRUD (nested items on create) |
| POST                          | `/api/orders/<id>/accept/`    | Owner accepts, sets prep time       |
| POST                          | `/api/orders/<id>/ready/`     | Kitchen ready → calls C++ optimiser |
| GET/POST/PATCH/DELETE         | `/api/drivers/`               | Driver CRUD                         |
| GET/POST/PATCH/DELETE         | `/api/deliveries/`            | Delivery records                    |
| GET/POST/PATCH/DELETE         | `/api/reviews/`               | Review CRUD                         |
| GET/POST/PATCH/DELETE         | `/api/ingredients/`           | Kitchen stockpile CRUD (staff write)|
| POST                          | `/api/ingredients/<id>/adjust/` | Restock/use: `{"delta": 2.5}`     |
| GET/POST/PATCH/DELETE         | `/api/recipe-items/`          | Connect dishes ↔ ingredients (staff write) |
| POST                          | `/api/auth/change-password/`  | Change own password (logged in)     |
| GET                           | `/api/kitchen/overview/`      | Virtual kitchen (staff): stock + portions cookable |
| GET/POST/PATCH/DELETE         | `/api/tables/`                | Dining tables CRUD (staff write)    |
| GET/POST                      | `/api/reservations/`          | Dine-in bookings (15-min hold)      |
| GET                           | `/api/reservations/availability/` | Free slots: `?date=…&party_size=…` |
| POST                          | `/api/reservations/<id>/confirm/` | Confirm within the hold         |
| POST                          | `/api/reservations/<id>/cancel/`  | Cancel a booking                |
| POST                          | `/api/reservations/<id>/seat/`    | Staff seats the arrived party   |
| GET                           | `/api/crow/health`            | C++ service liveness                |
| POST                          | `/api/crow/optimize-route`    | C++ route optimisation              |

## Running the unit tests

```bash
docker compose exec backend-django python manage.py test
```

(Or locally: in `backend_django/`, set `DB_ENGINE=sqlite`, install
`requirements.txt`, and run `python manage.py test`.)

## Repository layout

```
toto-restaurant/
├── devops/            docker-compose.yml, .env.example   (start here)
├── frontend/          React + TypeScript (Vite)
├── gateway/           Django proxy (no database)
├── backend_django/    Django + DRF backend (owns PostgreSQL)
│   └── core/          models, serializers, viewsets, tests, seed data
└── backend_crow/      C++ Crow compute service (CMake)
```

## Notes & troubleshooting

- **Offline C++ build:** `crow_all.h` is vendored in `backend_crow/include/`,
  so the C++ service compiles without downloading anything.
- **Ports already in use:** if 3000/8000/8001/9000/5432 are taken, edit the
  `ports:` mappings in `devops/docker-compose.yml`.
- **Reset the database:** `docker compose down -v` removes the Postgres volume;
  the next `up` re-seeds the demo data.
- **Seed data:** an `admin`/`admin123` superuser, a small Italian menu, and two
  drivers are created automatically on first backend start.
```
