# RailSync 🚆

A high-frequency railway reservation engine built with a hybrid architecture — a multithreaded **C++ core** handles pathfinding and seat allocation, wired into a **Python Flask** backend through a custom FFI layer (`ctypes`).

## Features

- **Fast pathfinding** — C++ core computes fastest routes in O(E + V log V) using a compiled shared library (`core_logic.dll` / `core_logic.so`) loaded directly into Python via `ctypes`
- **Live seat allocation** — batch seat assignment (Confirmed / RAC / Waitlist) computed in C++ for low latency
- **Booking flow** — search trains, book tickets, seat selection, PNR status lookup, cancellation with automatic RAC → CNF and WL → RAC promotion
- **Admin dashboard** — manage stations, routes, trains, and coaches; auto-generate seat maps per coach
- **PDF tickets** — generates downloadable ticket PDFs (`xhtml2pdf`)
- **Route maps** — interactive route visualization using `folium`
- **Email notifications** — password reset codes and ticket confirmations via SMTP
- **Auth** — session-based login for users and admins, CSRF-protected forms, hashed passwords (`werkzeug.security`)

## Tech Stack

| Layer | Tech |
|---|---|
| Backend | Python, Flask |
| Core engine | C++ (compiled `.so` / `.dll`, called via `ctypes`) |
| Database | MySQL (`pymysql`) |
| PDF generation | `xhtml2pdf` |
| Maps | `folium` |
| Email | SMTP via `dotenv`-configured credentials |

## Project Structure

```
railway-hf/
├── core_logic/         # Compiled C++ pathfinding/seat-allocation engine
├── database/            # DB schema / seed data
├── static/              # CSS, JS, static assets
├── templates/            # Jinja2 HTML templates
├── main.py               # Flask app entrypoint & routes
├── db_utils.py            # DB connection helper
├── security_utils.py       # Input validation, CSRF
├── email_utils.py           # Mail sending (reset + ticket emails)
├── create_admin.py           # Script to create an admin user
├── seed_database.py           # Seed sample data
├── full_system_setup.py        # One-shot setup script
├── build.sh                     # Build script (likely compiles the C++ core)
└── requirements / .env          # Config (see setup below)
```

## Setup

1. **Clone the repo**
   ```bash
   git clone https://github.com/sunkencartoon97/railway-hf.git
   cd railway-hf
   ```

2. **Install Python dependencies**
   ```bash
   pip install -r requirements.txt
   ```
   *(add a `requirements.txt` if one doesn't exist yet — this repo currently doesn't seem to ship one)*

3. **Build the C++ core**
   ```bash
   bash build.sh
   ```
   This should produce `core_logic/core_logic.so` (Linux) or `core_logic/core_logic.dll` (Windows).

4. **Configure environment variables** — create a `.env` file (do **not** commit this):
   ```
   SECRET_KEY=your-random-secret-key
   DB_HOST=...
   DB_USER=...
   DB_PASSWORD=...
   DB_NAME=...
   MAIL_USERNAME=...
   MAIL_PASSWORD=...
   ```

5. **Set up the database**
   ```bash
   python full_system_setup.py
   # or
   python seed_database.py
   python create_admin.py
   ```

6. **Run the app**
   ```bash
   python main.py
   ```
   App runs on `http://0.0.0.0:5000` by default.

## Deployment

Designed to run on **Railway**, with the C++ core compiled at build time and Flask serving as the web process.

## ⚠️ Security note

This repo currently has a `.env` file committed to the repository. If it contains real credentials, rotate them immediately and remove the file from git history — do not just delete it in a new commit, since it will still be visible in past commits.

## License

Add a license (MIT, etc.) if you intend for others to use or contribute to this code.
