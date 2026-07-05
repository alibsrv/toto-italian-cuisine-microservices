# UML Diagram Prompts — Toto Italian Cuisine (TIC)

Detailed, code-accurate specifications for every diagram the report needs.
Each prompt is self-contained: actors/classes/messages use the exact names
from the code so the marker can match diagrams to implementation (the brief
explicitly evaluates features *against* the UML). Draw in draw.io
(diagrams.net) → File → Export as PNG for the report.

---

## 1. USE CASE DIAGRAMS (five diagrams — one per subsystem)

One giant diagram with ~30 use cases is unreadable; split by subsystem so
each diagram sits next to the matching functional-requirements table in the
report and stays clean.

**Shared actors** (reuse the same names in every diagram):
**Guest** (unauthenticated) · **Customer** (generalization arrow to Guest) ·
**Manager (Toto)**, **Chef**, **Driver** (optionally generalized from an
abstract **Staff**) · **C++ Route Optimiser** («system», external, only in 1e).

### Prompt 1a — Accounts & Profile

System boundary "Account Management". Actors: Guest, Customer.

- *Guest:* Register account · Log in · Reset password («include»: Verify email + phone on file)
- *Customer:* Change password («include»: Verify current password) · Edit profile (name/phone/address) · Delete account («include»: Anonymise past orders) · View loyalty points & history
- Show the Customer→Guest generalization here (once is enough).

### Prompt 1b — Menu & Ordering

System boundary "Ordering". Actors: Guest, Customer, Manager.

- *Guest:* Browse menu · Search dishes/ingredients · Filter by category
- *Customer:* Add dish to cart («extend»: Exclude ingredients) · Place order («include»: Validate stock) · Pay for order («extend»: Redeem loyalty points; «extend»: Simulated card payment; «extend»: Cash on delivery) · Track order live · View order history · Reorder past order · Review order
- *Manager:* Add menu item · Edit menu item (all fields) · Delete menu item · Manage categories
- Note on the diagram: "Place order" requires authentication — owned by Customer, not Guest.

### Prompt 1c — Dine-in Reservations

System boundary "Dine-in". Actors: Customer, Manager.

- *Customer:* Check slot availability · Reserve table («include»: Check slot availability; «include»: Hold table for 15 minutes) · Confirm reservation (within hold) · Cancel reservation
- *Manager (staff):* Seat arrived party · Cancel any reservation · Manage tables (add/deactivate)
- Add a note box: unconfirmed holds expire automatically after 15 minutes and free the table.

### Prompt 1d — Kitchen & Inventory (virtual kitchen)

System boundary "Kitchen". Actors: Chef, Manager (Manager has access to all Chef use cases — draw Manager→Chef generalization or duplicate the associations).

- *Chef:* View kitchen queue · Accept order (set prep time) · Start preparing order · Mark order ready · View virtual kitchen (stock levels + portions possible per dish) · Restock / adjust ingredient · Edit dish recipe («include»: Connect ingredient; «include»: Disconnect ingredient)
- Add a note box: placing an order automatically draws recipe ingredients from the stockpile.

### Prompt 1e — Delivery & Fulfilment

System boundary "Delivery". Actors: Chef, Driver, Manager, Customer, and the **C++ Route Optimiser** «system» actor on the right.

- *Chef:* Mark order ready («include»: Assign driver & plan route — draw the association from that included use case to the C++ Route Optimiser actor)
- *Driver:* View active deliveries · Mark order delivered («extend»: Collect cash payment when COD)
- *Manager:* Manage drivers (add, set online/offline, position)
- *Customer:* Track delivery (driver name + ETA)

---

## 2. CLASS DIAGRAM (one diagram, or split into the three packages below)

Use proper UML: class boxes with attributes (name: type) and key methods,
association lines with multiplicities, filled diamond only if you argue
composition (OrderItem cannot exist without Order — composition is correct
there), «enumeration» boxes for the status enums.

### Prompt 2a — package `accounts`

- **User** (from Django, mark «framework») : id, username, email, password (hashed), first_name, is_staff: bool
- **CustomerProfile** : role: Role, phone: str, address: str, loyalty_points: int, lat: float, lng: float — **1 — 1** with User
- **LoyaltyTransaction** : points: int (±), reason: str, created_at — **User 1 — \* LoyaltyTransaction**
- «enumeration» **Role** : customer, manager, chef, driver

### Prompt 2b — package `core` (catalog + kitchen)

- **Category** : name — **1 — 0..\*** MenuItem (SET_NULL: MenuItem.category is optional)
- **MenuItem** : name, description, ingredients: str (comma-separated, excludable), price: Decimal, is_available: bool, stock: int (ready portions), image_url
- **Ingredient** : name, unit, quantity: float, low_stock_threshold: float, /is_low: bool (derived property)
- **RecipeItem** : amount: float (per portion) — association class connecting **MenuItem 1 — \* RecipeItem \* — 1 Ingredient** (unique per pair). This is the many-to-many that makes one ingredient serve many dishes.
- **Table** : number: int, seats: int, is_active: bool
- **Reservation** : guest_name, phone, party_size: int, start_time: datetime, duration_minutes: int = 90, status: ReservationStatus, hold_expires_at: datetime, /end_time (derived); constants HOLD_MINUTES = 15 — **Table 1 — \*** Reservation, **User 0..1 — \*** Reservation (SET_NULL keeps history)
- «enumeration» **ReservationStatus** : PENDING, CONFIRMED, SEATED, CANCELLED, EXPIRED

### Prompt 2c — package `core` (ordering + delivery)

- **Order** : customer_name, address, lat, lng, status: OrderStatus, prep_minutes: int, subtotal/delivery_fee/total: Decimal, created_at; method **recompute_totals(delivery_fee)** — **User 0..1 — \*** Order (SET_NULL + anonymisation on account delete)
- **OrderItem** : name_snapshot, unit_price: Decimal (snapshotted at order time), qty: int, note: str (the "No Spicy salami" exclusions) — **Order 1 —composition— \*** OrderItem; **MenuItem 0..1 — \*** OrderItem
- **Payment** : method: PaymentMethod, status: PaymentStatus, amount: Decimal — **Order 1 — 0..1** Payment
- **Delivery** : eta_minutes: int, route: JSON, is_delivered: bool — **Order 1 — 0..1** Delivery; **Driver 0..1 — \*** Delivery
- **Driver** : name, phone, is_online: bool, lat, lng
- **Review** : food_rating: int, delivery_rating: int, comment — **Order 1 — \*** Review
- «enumeration» **OrderStatus** : PLACED, CONFIRMED, PREPARING, READY, OUT_FOR_DELIVERY, DELIVERED, CANCELLED
- «enumeration» **PaymentMethod** : COD, CARD ; «enumeration» **PaymentStatus** : PENDING, PAID, FAILED

---

## 3. SEQUENCE DIAGRAMS (one per critical use case)

Lifelines to reuse in all of them (left → right):
**:Browser (React)** → **:Gateway (Django proxy)** → **:Backend (Django/DRF)** → **:PostgreSQL** and, where relevant, **:Crow service (C++)**. The gateway always just forwards (`/api/…` → backend, `/api/crow/…` → Crow) — show it as a thin pass-through on every call; that is your architecture's key point.

### Prompt 3a — Register & Login

1. Browser → Gateway: `POST /api/auth/register/ {name, email, password, password2}`
2. Gateway → Backend: forward
3. Backend → Backend: validate (alt frame: duplicate email → 400; weak password → 400; mismatch → 400)
4. Backend → PostgreSQL: `INSERT User (username=email)`, `INSERT CustomerProfile`
5. Backend → Backend: create auth Token
6. Backend ⇢ Browser: `201 {token, user}` — browser stores token in localStorage
7. Login variant: `POST /api/auth/login/` — alt frame: authenticate by username==email; on failure, fallback lookup by email (seeded staff accounts); else `401 Invalid email or password`.

### Prompt 3b — Place Order (cart) & Pay

1. Browser → Gateway → Backend: `POST /api/orders/` with `Authorization: Token`, body `{customer_name, address, delivery_fee, items:[{menu_item, qty, note}]}`
2. Backend: **transaction frame** around: stock check per line (alt: insufficient → 400, rollback), `INSERT Order`, per line: `INSERT OrderItem` (snapshot name+price), `UPDATE MenuItem.stock −qty` (0 → is_available=false), loop over RecipeItem: `UPDATE Ingredient.quantity −amount×qty`, then `recompute_totals()` and `UPDATE Order`
3. Backend ⇢ Browser: `201 {id, total}` → browser opens payment modal
4. Browser → Gateway → Backend: `POST /api/orders/{id}/pay/ {method, card_number?, redeem_points?}`
5. Backend alt frames: already PAID → 400 · card ends 0002 → Payment FAILED, `402` · else: redeem points (−N, LoyaltyTransaction), `Payment PAID/PENDING`, earn points (+int(total), +10 bonus if > €20)
6. Backend ⇢ Browser: `200 {status, points_earned, points_balance}`

### Prompt 3c — Mark Ready → C++ Route Optimisation (the distributed call)

1. Chef's Browser → Gateway → Backend: `POST /api/orders/{id}/ready/` (guard: staff only, else 403)
2. Backend → PostgreSQL: `UPDATE Order.status = READY`; `SELECT drivers WHERE is_online AND position known`
3. Backend → **Crow service**: `POST /optimize-route {restaurant, drivers[], orders[]}` (timeout 10 s)
4. Crow internal note: greedy nearest-driver assignment + nearest-neighbour stop ordering (haversine distance), ETA = km × 2 min
5. Crow ⇢ Backend: `{assignments:[{driver_id, stops, eta_minutes}]}`
6. Backend → PostgreSQL: `INSERT/UPDATE Delivery {driver, eta, route}`; `UPDATE Order.status = OUT_FOR_DELIVERY`
7. **alt frame — Crow unreachable:** Backend catches the exception, still creates the Delivery without route/driver (graceful degradation)
8. Backend ⇢ Browser: `200 {order, delivery}` — customer's OrdersPage picks the change up on its 4-second poll (show as async loop on the customer lifeline if you want the live-tracking detail)

### Prompt 3d — Reserve a Table (15-minute hold)

1. Browser → Gateway → Backend: `GET /api/reservations/availability/?date=D&party_size=N` → Backend expires stale holds (`UPDATE … SET EXPIRED WHERE hold_expires_at < now`), checks each slot for the smallest free table → `200 {slots:[{time, free}]}`
2. Browser → Gateway → Backend: `POST /api/reservations/ {date, time, party_size, guest_name, phone}` (guard: logged in, else 401)
3. Backend alt frames: invalid slot/date/past → 400 · no fitting table free (overlap = existing PENDING/CONFIRMED/SEATED within ±90 min on same table) → 400
4. Backend → PostgreSQL: `INSERT Reservation {status=PENDING, hold_expires_at = now + 15 min}`
5. Backend ⇢ Browser: `201 {…, seconds_left}` — browser runs the countdown
6. Within the hold: Browser → Backend `POST /api/reservations/{id}/confirm/` → status CONFIRMED, hold cleared
7. **alt frame — hold lapses:** next read flips status to EXPIRED; the slot books again

### Prompt 3e (optional, easy extra marks) — Delete Account with Anonymisation

`DELETE /api/auth/me/` → Backend: `UPDATE Order SET customer_name='Anonymised customer', address='' WHERE customer=user` → `DELETE User` (cascade: profile, token; orders survive via SET_NULL) → `204`.

---

## 4. BONUS DIAGRAMS (the brief awards extra diagrams)

**Deployment diagram prompt:** one node "Docker host", inside it five «container» nodes on a bridge network `toto_net`: frontend (Node/Vite, :3000), gateway (Django, :8000), backend-django (Django/DRF, :8001→8000), backend-crow (C++/Crow, :9000), db (PostgreSQL 16, :5432, volume `toto_pgdata`). Browser node outside connects **only** to frontend (:3000) and gateway (:8000) — annotate that the gateway hides the internal topology.

**State machine prompt (Order):** PLACED → CONFIRMED → PREPARING → READY → OUT_FOR_DELIVERY → DELIVERED, with CANCELLED reachable from early states; annotate READY→OUT_FOR_DELIVERY with "C++ optimiser assigns driver". A second one for Reservation: PENDING → CONFIRMED → SEATED, PENDING → EXPIRED (after 15 min), PENDING/CONFIRMED → CANCELLED.

---

**Consistency checklist before you export:** every class in the class diagram
exists in `core/models.py` / `accounts/models.py` with the same name; every
sequence message is a real endpoint from the README's API table; actor names
match the Role enum. That alignment is what the rubric's "code reflects the
UML" marks check.
