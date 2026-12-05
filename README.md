# Bank Auction Portal

A Django web application for listing and exploring **bank auction properties** in India. Visitors can search and filter listings, shortlist and compare them, and download auction details. Administrators manage properties, banks and categories.

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-database-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)

## Features

### For visitors
- **Landing page** with live figures, auctions ending soon, and popular categories and cities
- **Search and filters** by keyword, location, state, city, PIN code, bank, property type, price range, auction date, possession type, loan availability and auction status
- **Sorting and incremental loading** of results, with search suggestions
- **Watchlist and compare** (up to 3 properties), saved in the visitor's browser
- **Light and dark themes**
- **About, FAQ, privacy and contact** pages

### For signed-in users
- Full property details
- Download an auction sheet as **PDF**
- Export search results to **Excel**

### Accounts
- Sign up, sign in and sign out
- Password reset with a one-time code sent by email

### For administrators
- Add, update and delete properties and banks
- Customised Django admin with a dashboard, filters and bulk actions (duplicate listings, set loan availability, download CSV)
- Auction IDs generated automatically (`<number>-<year>`)
- Optional **gold auction** module, switched off by default

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Django 5.2 |
| Database | PostgreSQL (psycopg 3 with connection pooling) |
| Frontend | Django templates, custom CSS and JavaScript |
| Documents | ReportLab (PDF), pandas and XlsxWriter (Excel) |
| Images and forms | Pillow, django-simple-captcha, django-widget-tweaks |
| Container | Docker and Docker Compose |

## Getting started

### Prerequisites
- Python 3.14 (the version used by this project)
- A PostgreSQL database, either local or hosted
- Git

### 1. Clone the repository
```bash
git clone https://github.com/polasandeepreddy/Bank-Auction.git
cd Bank-Auction
```

### 2. Create a virtual environment
```bash
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure the environment
Create a file named `.env` in the project root:

```env
# Required
DATABASE_URL=postgresql://USER:PASSWORD@HOST:5432/DBNAME

# For a local PostgreSQL server without SSL, use this form instead:
# DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/DBNAME?sslmode=disable

# Recommended: a long random string
SECRET_KEY=replace-with-your-own-secret-key

# Needed for contact and password reset emails (a Gmail app password)
EMAIL_HOST_PASSWORD=your-app-password
```

You can generate a secret key with:
```bash
python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"
```

The sending email address is set in `property/settings.py` (`EMAIL_HOST_USER`). Change it to your own.

> **Never commit `.env` or database files.** They are listed in `.gitignore`.

### 5. Set up the database
```bash
python manage.py migrate
python manage.py createsuperuser
```

### 6. Run the server
```bash
python manage.py runserver
```

| Page | Address |
|---|---|
| Website | http://127.0.0.1:8000/ |
| Admin | http://127.0.0.1:8000/admin/ |

Add at least one **bank** and one **category** in the admin before adding properties.

## Running with Docker

With your `.env` file in place:

```bash
docker compose up -d --build
```

Open http://127.0.0.1:8080/. To stop:

```bash
docker compose down
```

The container connects to the database named in `DATABASE_URL`; Compose does not start a database. Inside the container, `localhost` means the container itself, so use a hosted database or a host name the container can reach. Run migrations with:

```bash
docker compose exec web python manage.py migrate
```

## Management commands

```bash
# Give an existing user full admin rights
python manage.py set_admin_permissions <username>

# Remove those rights
python manage.py remove_admin_permissions <username>
```

## Configuration

| Setting (`property/settings.py`) | Purpose | Default |
|---|---|---|
| `SHOW_GOLD_AUCTION` | Show the gold auction pages | `False` |
| `SESSION_COOKIE_AGE` | Idle time before sign-out | 15 minutes |
| `TIME_ZONE` | Time zone for auction dates | `Asia/Kolkata` |

## Project structure

```
Bank-Auction/
├── manage.py
├── requirements.txt
├── Dockerfile
├── compose.yaml
├── property/                 # Project settings and root URLs
├── propertyapp/              # Main application
│   ├── models.py             # Bank, Category, Property, GoldAuction
│   ├── views.py
│   ├── urls.py
│   ├── forms.py
│   ├── admin.py
│   ├── property_pdf.py       # Auction sheet PDF
│   ├── listing_cache.py      # Caching for public listings
│   ├── fast_auth.py          # Cached sessions and sign-in
│   ├── management/commands/
│   ├── migrations/
│   ├── static/propertyapp/   # CSS, JavaScript, images
│   └── templates/properties/
├── templates/admin/          # Admin theme
└── media/                    # Uploaded property images
```

## Before deploying to production

The current setup is meant for development. Before putting it on a public server:

- [ ] Set `DEBUG = False` and fill in `ALLOWED_HOSTS`
- [ ] Set a strong, unique `SECRET_KEY`
- [ ] Replace `runserver` with a production server such as Gunicorn behind a reverse proxy
- [ ] Serve static and media files through the web server or object storage
- [ ] Enable HTTPS and secure cookies
- [ ] Use a shared cache such as Redis if you run more than one process
- [ ] Run `python manage.py check --deploy`
