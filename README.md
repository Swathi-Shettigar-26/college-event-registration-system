# College Event Registration System

A full-featured Flask + MySQL web application for managing college events and student registrations. Built as a DevOps course project.

---

## Features

- **Public Homepage** – Browse upcoming events with details and available seats.
- **Student Registration** – Register for events with validation, duplicate prevention, and seat management.
- **Admin Authentication** – Secure login with Werkzeug password hashing and Flask sessions.
- **Event CRUD** – Create, edit, and delete events from the admin dashboard.
- **Registration Management** – Search, filter by event, paginate, and cancel registrations.
- **Dashboard Statistics** – Live stats, Chart.js bar chart, most popular event, and recent registrations.
- **Automated Tests** – 44 pytest tests covering all routes and edge cases.

---

## Tech Stack

| Layer     | Technology              |
|-----------|-------------------------|
| Backend   | Python 3.11, Flask      |
| Database  | MySQL                   |
| Frontend  | HTML, CSS, Chart.js     |
| Testing   | pytest                  |
| Server    | Gunicorn (production)   |

---

## Project Structure

```
event-registration/
├── app/
│   ├── app.py                  # Flask application (routes, DB helpers)
│   ├── requirements.txt        # Python dependencies
│   ├── static/
│   │   └── style.css           # Application styles
│   └── templates/
│       ├── base.html           # Base layout
│       ├── index.html          # Public event listing
│       ├── event_detail.html   # Single event view
│       ├── register.html       # Student registration form
│       ├── registration_success.html
│       ├── login.html          # Admin login
│       ├── admin.html          # Admin dashboard & stats
│       ├── event_form.html     # Add / Edit event form
│       └── manage_registrations.html
├── tests/
│   └── test_app.py             # 44 automated tests
├── schema.sql                  # Database schema & sample data
├── create_admin.py             # Admin user seeding script
├── .env.example                # Environment variable template
├── .gitignore
└── README.md
```

---

## Setup Instructions

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd event-registration
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# Linux / macOS
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r app/requirements.txt
pip install pytest   # for running tests
```

### 4. Configure Environment Variables

```bash
cp .env.example .env
# Edit .env with your MySQL credentials and a strong SECRET_KEY
```

### 5. Initialize the Database

```bash
mysql -u root -p < schema.sql
```

### 6. Create an Admin User

```bash
python create_admin.py              # uses ADMIN_USERNAME / ADMIN_PASSWORD from .env
python create_admin.py myuser pass  # or provide credentials directly
```

### 7. Run the Application

```bash
# Development
python app/app.py

# Production
gunicorn -w 4 -b 0.0.0.0:5000 app.app:app
```

Visit `http://localhost:5000` in your browser.

---

## Running Tests

```bash
python -m pytest tests/test_app.py -v
```

All 44 tests should pass. Tests use mocked database connections and do not require a live MySQL instance.

---

## Environment Variables

| Variable         | Description                        | Default              |
|------------------|------------------------------------|----------------------|
| `DB_HOST`        | MySQL host                         | `localhost`          |
| `DB_USER`        | MySQL username                     | `root`              |
| `DB_PASSWORD`    | MySQL password                     | (empty)             |
| `DB_NAME`        | Database name                      | `event_registration` |
| `SECRET_KEY`     | Flask session secret key           | `dev-secret-key`    |
| `FLASK_DEBUG`    | Enable debug mode (`true`/`false`) | `false`             |
| `ADMIN_USERNAME` | Default admin username             | `admin`             |
| `ADMIN_PASSWORD` | Default admin password             | `admin123`          |

---

## Routes

| Method | Route                              | Access  | Description                      |
|--------|-------------------------------------|---------|----------------------------------|
| GET    | `/`                                 | Public  | Homepage – list all events       |
| GET    | `/health`                           | Public  | Health check endpoint            |
| GET    | `/events/<id>`                      | Public  | Event detail page                |
| GET/POST | `/events/<id>/register`           | Public  | Student registration form & confirmation |
| GET/POST | `/admin/login`                    | Public  | Admin login                      |
| GET    | `/admin/logout`                     | Admin   | Logout                           |
| GET    | `/admin`                            | Admin   | Dashboard with statistics        |
| GET/POST | `/admin/events/new`               | Admin   | Add new event                    |
| GET/POST | `/admin/events/<id>/edit`         | Admin   | Edit event                       |
| POST   | `/admin/events/<id>/delete`         | Admin   | Delete event                     |
| GET    | `/admin/registrations`              | Admin   | Manage registrations             |
| POST   | `/admin/registrations/<id>/delete`  | Admin   | Cancel a registration            |

---

## Known Limitations

- **No CSRF protection** – State-changing forms do not include CSRF tokens. For production, integrate Flask-WTF.
- **No HTTPS** – Should be handled by a reverse proxy (e.g., Nginx) in production.
- **Single admin role** – No role-based access control beyond admin/non-admin.

---

## License

This project is developed for educational purposes as part of a DevOps course.
