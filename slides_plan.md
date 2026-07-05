# Presentation Plan — Toto Italian Cuisine (LZPMPC005L)

Built around the rubric: slides 10 pts (scope 2 · implemented-vs-not 3 · UML 3 ·
architecture + conclusion/challenges 2), oral 7, live demo 8, discussion 5.
Plan assumes ~12 minutes talk + demo; timings per slide below — adjust to your
actual slot and **rehearse with a timer** (timing alone is 3 pts on the marker form).

---

## Slide 1 — Title (15 s)
- "Toto Italian Cuisine — a distributed ordering, delivery & dine-in platform"
- Course code, your name, date. One appetizing screenshot of the menu page as background.
- **Say:** one-sentence pitch — "I built Toto his own Lieferando, so he stops paying platform fees."

## Slide 2 — Problem & Scope (1 min) → rubric "scope" (2 pts)
- The story in 3 bullets: restaurant depends on Liferindo → rising fees → wants its own platform with the same features, for one restaurant.
- Scope line: customers (order, pay, reserve), staff (kitchen, inventory, delivery), owner (menu, oversight).
- Out of scope (say it explicitly — it shows judgment): real payment processing, multi-restaurant support.

## Slide 3 — Features: implemented vs not (1 min) → 3 pts
Two-column table. Be honest — the rubric explicitly rewards showing BOTH.

| Implemented | Not implemented (future work) |
|---|---|
| Auth + roles (customer/manager/chef/driver), password change/reset | Real payment gateway (Stripe test mode) |
| Menu CRUD from UI, search, categories | WebSockets (I poll every 4 s instead) |
| Cart, ingredient exclusions, simulated card/COD payments | Delivery zones & dynamic fees |
| Loyalty points (earn/redeem) | Email notifications |
| Order lifecycle + live tracking, history, reorder | Reviews shown on menu (stored only) |
| Dine-in reservations with 15-min hold | Opening-hours enforcement |
| Ingredient stockpile + recipes ("virtual kitchen") | |
| C++ route optimisation for deliveries | |

## Slide 4 — Architecture (1.5 min) → part of 2 pts + demo discussion
- Diagram of the five containers (reuse your deployment diagram): Browser → Frontend (React/TS :3000) → Gateway (Django :8000) → Backend (Django/DRF :8001) + Crow (C++ :9000) → PostgreSQL.
- Bullets: 3 languages (Python, C++, TypeScript) · every service its own Docker container/IP · **gateway hides internal topology** — the browser only ever knows :8000.
- **Say:** why this split — CRUD/business logic suits Python+ORM; CPU-bound route computation suits compiled C++; the gateway means backends can move/scale without the client noticing.

## Slide 5 — Use case diagrams (1 min) → part of UML 3 pts
- Don't show all five — show the **Ordering** and **Kitchen & Inventory** diagrams (most use cases, clearest actor separation). Mention the other three exist in the report.
- **Say:** walk ONE path aloud: "a Customer places an order, which includes stock validation and extends into ingredient exclusion…"

## Slide 6 — Class diagram (1 min)
- Show the ordering package (Order, OrderItem, Payment, Delivery, Driver + enums). Inset thumbnail of the kitchen package (MenuItem–RecipeItem–Ingredient many-to-many).
- **Say:** "every class here is literally a Django model — same names in `core/models.py`" (that's the code-reflects-UML criterion), and explain ONE design decision: `OrderItem` snapshots name+price so menu edits don't rewrite history.

## Slide 7 — Sequence diagram: Mark Ready → C++ optimiser (1.5 min)
- THE distributed-system slide: Chef → Gateway → Django → Crow → PostgreSQL, with the alt-frame "Crow down → order still ships, no route" (graceful degradation).
- **Say:** cross-service call is plain HTTP/JSON inside the Docker network; 10 s timeout; degradation keeps the restaurant working if one service dies.

## Slide 8 — Code spotlight #1: transactional order placement (1 min)
Snippet (trimmed) from `core/serializers.py`:
```python
@transaction.atomic
def create(self, validated_data):
    for item in items_data:                      # 1) validate all stock first
        if menu_item.stock < qty:
            raise serializers.ValidationError(...)
    order = Order.objects.create(**validated_data)
    for item in items_data:                      # 2) snapshot price, draw stock
        OrderItem.objects.create(..., unit_price=menu_item.price, ...)
        menu_item.stock -= qty
        for r in menu_item.recipe.all():         # 3) spend recipe ingredients
            r.ingredient.quantity -= r.amount * qty
```
- **Say:** all-or-nothing — a failure mid-way rolls everything back; and this one method connects orders → dish stock → the chefs' ingredient stockpile.

## Slide 9 — Code spotlight #2: the C++ optimiser (1 min)
Snippet from `backend_crow/src/main.cpp`:
```cpp
// Greedy assignment: each order goes to the nearest driver.
double haversine_km(const Point& a, const Point& b) { ... }
for (const auto& stop : orders) {
    for (size_t i = 0; i < drivers.size(); ++i)
        if (haversine_km(drivers[i].pos, stop.pos) < best) best_i = i;
    assigned[best_i].push_back(stop);
}   // then nearest-neighbour route per driver, ETA = km * 2 min
```
- **Say:** vehicle-routing is a combinatorial problem that runs on every order — a defensible reason for a compiled language; heuristic (greedy + nearest neighbour), not optimal, and you know it — say that before they ask.

## Slide 10 — Code spotlight #3: 15-minute reservation hold (45 s)
```python
def _expire_stale_holds(self):
    Reservation.objects.filter(
        status=PENDING, hold_expires_at__lt=timezone.now(),
    ).update(status=EXPIRED)   # lazy expiry — runs on every read
```
- **Say:** design choice — lazy expiry instead of a cron/scheduler: simpler, no extra process, and correctness only matters at read time anyway.

## Slide 11 — Error handling & testing (45 s)
- ~48 unit tests: permissions, stock, payments (declined card, double-pay guard), loyalty math, reservation double-booking, recipe→portions math. Command: `python manage.py test`.
- Error handling at every layer: DRF field validation (400 with per-field messages) · 402 declined card · 403 role guards · gateway 503 when a backend is down · frontend flattens DRF errors into readable messages.
- Show one test name list screenshot, not code.

## Slide 12 — LIVE DEMO (3–4 min) → 8 pts, plan it like a script
Have the stack ALREADY RUNNING (`docker compose up` before class) and a fresh DB (`down -v` + `up`). Script:
1. Register a customer → menu: search "salami", open Diavola, **untick Spicy salami**, add to cart, add a drink, checkout.
2. Pay with card ending **0002 → declined** (show the error handling!), retry with another number → paid, loyalty points appear in header.
3. Log in as chef (`chef@toto.local`) → Kitchen: accept → preparing → **ready** → point out the C++ service assigned a driver + ETA. Open **Stockpile**: ingredient bars dropped from the order; connect an ingredient to a dish, portions recalc.
4. Back as customer → My orders: live tracker moved; **Dine in**: reserve a table, show the 15-min countdown, confirm.
- **Backup plan (do not skip this):** screenshots/screen-recording of every step in the appendix slides in case Docker misbehaves — a failed demo without backup loses the full 8 pts.

## Slide 13 — Challenges & solutions (1 min) → part of 2 pts + reflection
Pick 3, one line each (these are real from this project — you can defend them):
- Docker service names with underscores break Django's Host-header validation (RFC 1034) → gateway rewrites the Host header, services renamed with hyphens.
- Stale DB volumes made features "disappear" (empty ingredients, missing roles) → idempotent seed with backfill.
- Crow service unavailability must not block orders → try/except + degrade to a delivery without route.
- (Alternative: timezone handling for reservation slots — store UTC, expose date/time strings.)

## Slide 14 — Conclusion & reflection (45 s) → reflection 2 pts
- What was built: all hard requirements met — 5 services, 3 languages, CRUD everywhere, UML-matched models, tested.
- What you learned: designing service boundaries, when to degrade vs fail, honest cost of distributed systems (debugging across 5 containers).
- What you'd do differently: WebSockets over polling, pin dependency versions from day one.

## Slide 15 — Thank you / Questions
- Repo layout mini-map + the demo accounts table, so it's on screen during Q&A.

---

## Q&A preparation (5 pts — they WILL ask these)

1. **Why C++ for the second backend?** CPU-bound combinatorial routing; also satisfies the 3-language requirement with a purpose, not decoration.
2. **Why a gateway? Why not let React call backends directly?** Hides topology, single origin for CORS/auth, backends can be moved or scaled without touching the client.
3. **Is your optimiser optimal?** No — greedy + nearest-neighbour heuristic; TSP is NP-hard; optimal for one order/one driver, approximate beyond. Know this cold.
4. **What if two customers order the last portion simultaneously?** Order creation runs in a DB transaction; stock is checked and decremented inside it.
5. **What happens when the C++ service is down?** Order still goes out — Delivery is created without a route (show the try/except if pressed).
6. **How is the 15-minute hold enforced without a scheduler?** Lazy expiry on read — explain why that's sufficient.
7. **Why PostgreSQL and not MongoDB?** Orders/payments/stock are relational with integrity constraints; ORM maps models 1:1 to the class diagram.
8. **How do you prevent double payment / double booking?** Idempotency guard on pay; overlap query on table+timeslot for reservations — both unit-tested.
9. **Security?** Token auth, role guards on every staff action, order list is private, passwords hashed by Django. Honest gap if asked: DEBUG=True and dev keys — would change for production.
10. **Where does UML map to code?** models.py = class diagram; viewset actions = sequence messages; Role enum = actors.

## Slide-deck hygiene
- Max ~6 bullets/slide, 24 pt+; diagrams exported as PNG at 2× so they're readable from the back.
- Snippets: 8–12 lines max, syntax-highlighted, trim comments except the one you'll speak to.
- Number the slides; markers note timing per section.
