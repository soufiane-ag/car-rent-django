# CarRent — Luxury Online Car Rental & Fleet Management Platform (Django 6)

**CarRent** is a modern, full-featured vehicle rental and fleet operations platform built with **Django 6**, **Pillow**, **ReportLab**, **Flatpickr**, and **Chart.js**. It pairs a sleek luxury-automotive customer storefront (live availability calendar, optional extras, verified customer reviews, wishlist, and side-by-side comparison) with a full SaaS Fleet Administration console (revenue analytics, occupancy tracking, license verification, payment statuses, PDF contracts, and CSV exports).

---

## Key Features & PRO Upgrades

### Customer Experience (Luxury Obsidian & Cobalt UI)
- **Live Date Availability Calendar (Flatpickr + JSON API)**: `GET /voitures/api/<id>/booked-dates/` disables already-reserved date intervals directly inside the booking picker and prevents overlapping bookings transactionally on the server.
- **Optional Extras & Live Price Breakdown**: Clients can add GPS (+40 DH/day), Baby Seat (+30 DH/day), Extra Driver (+50 DH/day), or Full Insurance (+80 DH/day) with instant promo-savings breakdown, strictly recalculated server-side.
- **Client PDF Rental Contracts**: Authenticated clients can download a branded, itemized **ReportLab PDF contract** (`GET /reservations/contrat/<id>/`) for confirmed and completed rentals with strict ownership protection.
- **Verified Customer Reviews**: 1–5 star ratings and comments restricted to clients who actually completed a rental (`statut='terminee'`, one review per reservation), displayed on catalog cards, comparison tables, and vehicle pages.
- **Wishlist & Vehicle Comparison**: AJAX heart toggle (`/voitures/favori/<id>/`), dedicated `/voitures/favoris/` wishlist page, and side-by-side 2–3 car comparison matrix (`/voitures/comparer/`).
- **Step-by-Step Booking Timeline & Profile License Upload**: Visual progress timeline on `/reservations/mes-reservations/`, driving license photo upload (`photo_permis`) on `/accounts/profile/update/`, SweetAlert2 confirmation dialogs, and custom styled `404` / `403` / `500` error pages.

### Fleet Administration Console
- **Revenue & Fleet Analytics (`Chart.js`)**: Monthly revenue (DH), top rented vehicles, booking volume, status distribution, fleet occupancy %, maintenance count, and pending license alerts.
- **Media `ImageField` + Pillow Processing**: Vehicle photos and driving licenses are validated and optimized with Pillow and served cleanly from `MEDIA_ROOT`.
- **Vehicle Fleet Statuses**: `Disponible`, `Louée`, and `En maintenance` (automatically blocks online reservations).
- **Payment Tracking & License Gate**: Payment statuses (`Non payé`, `Acompte versé`, `Payé`) + visual warning badges and SweetAlert2 prompt when validating a booking for an unverified driving license.
- **UTF-8 BOM CSV Export**: One-click Excel-ready CSV export of filtered reservations (`GET /reservations/admin/export-csv/`).

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python 3.13, Django 6.0.5, SQLite (default) / MySQL (`DB_ENGINE=mysql`) |
| **Media & Documents** | Pillow 12 (`ImageField`), ReportLab (PDF contracts), CSV (UTF-8 BOM) |
| **Frontend** | Django Templates, Custom Modular CSS (`pro-theme.css`), Outfit & Plus Jakarta Sans, Flatpickr, Chart.js, SweetAlert2, Font Awesome 6 |

---

## Setup & Quick Start

```bash
cd location
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r ..\requirements.txt

cp ..\.env.example .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open `http://127.0.0.1:8000/`.

### Demo Accounts (seeded by `seed_demo`)
| Role | Username | Password |
| :--- | :--- | :--- |
| **Administrator** | `admin` | `Admin1234!` |
| **Verified Client** | `client` | `Client1234!` |
| **Unverified License Client** | `sara_driver` | `Client1234!` |

---

## Automated Tests

Run the full Django test suite (26 automated unit & integration tests):
```bash
cd location
python manage.py test -v 2
```
