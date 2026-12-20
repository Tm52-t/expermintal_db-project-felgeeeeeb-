# Zanussi Lite — Compact E-Commerce Order Processing System (`project-20261217-lite`)

A streamlined, easy-to-present **8-table (3NF / BCNF)** implementation of the **E-Commerce Order Processing System** for **Zanussi Home Appliances**, covering every Admin (`A1`–`A5`), Customer (`C1`–`C5`), and Database (`D1`–`D3`) requirement.
## student 
- Name: Taha
- ID:2304236
## Files
- `database_DDL.sql` — 8 normalized tables, `CHECK` constraints, and 8 triggers (`SIGNAL SQLSTATE '45000'`).
- `database_DML.sql` — Demo users, suppliers, 8 Zanussi appliances, promo codes, supplier orders, customer orders, and cart items.
- `website/` — Minimal Flask + PyMySQL app (`db.py` + `app.py` + Jinja2 templates).
- `report.pdf` — Complete design report (ERD, Relational Schema, `UNF -> 1NF -> 2NF -> 3NF/BCNF` proof, constraints/triggers, and UI screenshots).

## How to Run
1. Load the database:
   ```bash
   mariadb -h 127.0.0.1 -P 3306 -u root -p < database_DDL.sql
   mariadb -h 127.0.0.1 -P 3306 -u root -p < database_DML.sql
   ```
2. Install dependencies & configure `.env`:
   ```bash
   cd website
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   cp .env.example .env
   ```
   Update `DB_USER`, `DB_PASSWORD`, and `DB_NAME=zanussi_lite` in `.env` (quote password if it contains `#`).
3. Start the server:
   ```bash
   .venv/bin/python3 app.py
   ```
   Open **http://127.0.0.1:5001** in your browser.

## Demo Accounts
- **Admin**: `admin@zanussi.eg` / `Admin@123`
- **Customer**: `sara@example.com` / `Customer@123`
- **Promo Codes**: `ZANUSSI10` (10% off), `SAVE500` (500 EGP off), `OLD2025` (expired — tests trigger)
