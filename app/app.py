from datetime import datetime
import os
import re
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
 
load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ['SECRET_KEY']

# ---------------------------------------------------------------------------
# Database helper
# ---------------------------------------------------------------------------


def get_db_connection():
    """Create and return a MySQL database connection."""

    db_config = {
        'host': os.environ.get('DB_HOST', 'localhost'),
        'port': int(os.environ.get('DB_PORT', 3306)),
        'user': os.environ.get('DB_USER', 'root'),
        'password': os.environ.get('DB_PASSWORD', ''),
        'database': os.environ.get('DB_NAME', 'event_registration'),
        'connection_timeout': 10,
        'autocommit': False
    }

    return mysql.connector.connect(**db_config)

    # Enable secure TLS for TiDB Cloud
    if os.environ.get('DB_SSL', 'false').lower() == 'true':
        import certifi
        db_config.update({
            'ssl_ca': certifi.where(),
            'ssl_verify_cert': True,
            'ssl_verify_identity': True
        })

    connection = mysql.connector.connect(**db_config)
    return connection



# ---------------------------------------------------------------------------
# Auth helper — login_required decorator
# ---------------------------------------------------------------------------

def login_required(f):
    """Redirect to login page if the user is not authenticated."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'admin_logged_in' not in session:
            flash('Please log in to access the admin panel.', 'error')
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function


# ---------------------------------------------------------------------------
# Public routes
# ---------------------------------------------------------------------------

@app.route('/')
def index():
    """Show all events as cards, ordered by date."""
    events = []
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            # Fetch events with their registration counts
            cursor.execute(
                'SELECT e.*, COALESCE(r.reg_count, 0) AS reg_count '
                'FROM events e '
                'LEFT JOIN (SELECT event_id, COUNT(*) AS reg_count FROM registrations GROUP BY event_id) r '
                'ON e.id = r.event_id '
                'ORDER BY e.event_date ASC'
            )
            events = cursor.fetchall()
        finally:
            cursor.close()
            conn.close()
    except mysql.connector.Error:
        # DB not available — show empty list gracefully
        events = []
    return render_template('index.html', events=events)


@app.route('/health')
def health():
    return 'OK', 200


# ---------------------------------------------------------------------------
# Event detail route
# ---------------------------------------------------------------------------

@app.route('/events/<int:event_id>')
def event_detail(event_id):
    """Show full details for a single event."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('SELECT * FROM events WHERE id = %s', (event_id,))
        event = cursor.fetchone()
        if not event:
            flash('Event not found.', 'error')
            return redirect(url_for('index'))

        # Count current registrations
        cursor.execute(
            'SELECT COUNT(*) AS reg_count FROM registrations WHERE event_id = %s',
            (event_id,)
        )
        result = cursor.fetchone()
        event['reg_count'] = result['reg_count']
    finally:
        cursor.close()
        conn.close()

    return render_template('event_detail.html', event=event)


# ---------------------------------------------------------------------------
# Student registration routes
# ---------------------------------------------------------------------------


@app.route('/events/<int:event_id>/register', methods=['GET', 'POST'])
def register_event(event_id):
    """Register a student for an event with database error handling."""

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        department = request.form.get('department', '').strip()
        year_of_study = request.form.get('year_of_study', '').strip()

        form_data = {
            'name': name,
            'email': email,
            'phone': phone,
            'department': department,
            'year_of_study': year_of_study
        }

        error = _validate_registration(
            name, email, phone, department, year_of_study
        )

        if error:
            flash(error, 'error')

            try:
                conn = get_db_connection()
                cursor = conn.cursor(dictionary=True)
                try:
                    cursor.execute(
                        'SELECT * FROM events WHERE id = %s', (event_id,)
                    )
                    event = cursor.fetchone()
                finally:
                    cursor.close()
                    conn.close()

            except mysql.connector.Error:
                app.logger.exception("Failed to fetch event")
                flash('Unable to load event. Please try again later.', 'error')
                return redirect(url_for('index'))

            if not event:
                flash('Event not found.', 'error')
                return redirect(url_for('index'))

            return render_template(
                'register.html', event=event, form=form_data
            )

        conn = None
        cursor = None
        event = None

        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            conn.start_transaction()

            cursor.execute(
                'SELECT * FROM events WHERE id = %s FOR UPDATE',
                (event_id,)
            )
            event = cursor.fetchone()

            if not event:
                conn.rollback()
                flash('Event not found.', 'error')
                return redirect(url_for('index'))

            cursor.execute(
                'SELECT COUNT(*) AS reg_count FROM registrations '
                'WHERE event_id = %s',
                (event_id,)
            )
            reg_count = cursor.fetchone()['reg_count']

            if reg_count >= event['seats']:
                conn.rollback()
                flash(
                    'Sorry, this event is fully booked. No seats available.',
                    'error'
                )
                return render_template(
                    'register.html', event=event, form=form_data
                )

            cursor.execute(
                'INSERT INTO registrations '
                '(event_id, name, email, phone, department, year_of_study) '
                'VALUES (%s, %s, %s, %s, %s, %s)',
                (event_id, name, email, phone, department, int(year_of_study))
            )

            conn.commit()

        except mysql.connector.IntegrityError:
            if conn:
                conn.rollback()

            flash(
                'You have already registered for this event with this email address.',
                'error'
            )

            if event:
                return render_template(
                    'register.html', event=event, form=form_data
                )

            return redirect(url_for('index'))

        except mysql.connector.Error:
            if conn:
                conn.rollback()

            app.logger.exception("Event registration database error")
            flash(
                'Registration failed due to a database error. Please try again later.',
                'error'
            )
            return redirect(url_for('index'))

        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

        return render_template(
            'registration_success.html', event=event, name=name
        )

    # GET: Display registration form
    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            'SELECT * FROM events WHERE id = %s', (event_id,)
        )
        event = cursor.fetchone()

    except mysql.connector.Error:
        app.logger.exception("Failed to load registration page")
        flash('Unable to load event. Please try again later.', 'error')
        return redirect(url_for('index'))

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

    if not event:
        flash('Event not found.', 'error')
        return redirect(url_for('index'))

    return render_template('register.html', event=event, form={})


# ---------------------------------------------------------------------------
# Admin authentication routes
# ---------------------------------------------------------------------------

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    """Secure admin login page."""

    if session.get('admin_logged_in'):
        return redirect(url_for('admin_dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        if not username or not password:
            flash('Username and password are required.', 'error')
            return render_template('login.html')

        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            try:
                cursor.execute(
                    'SELECT * FROM admins WHERE username = %s',
                    (username,)
                )
                admin = cursor.fetchone()
            finally:
                cursor.close()
                conn.close()

        except mysql.connector.Error:
            app.logger.exception("Admin login database error")
            flash('Database error. Please try again later.', 'error')
            return render_template('login.html')

        if admin and check_password_hash(
            admin['password_hash'], password
        ):
            session.clear()
            session['admin_logged_in'] = True
            session['admin_username'] = admin['username']

            flash('Logged in successfully.', 'success')
            return redirect(url_for('admin_dashboard'))

        flash('Invalid username or password.', 'error')
        return render_template('login.html')

    return render_template('login.html')


@app.route('/admin/logout')
def admin_logout():
    """Log out the admin and clear session."""
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('admin_login'))

# ---------------------------------------------------------------------------
# Admin routes — event CRUD (all protected)
# ---------------------------------------------------------------------------

@app.route('/admin')
@login_required
def admin_dashboard():
    """Admin dashboard with statistics, chart data, and event table."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # -- Summary statistics --
        cursor.execute('SELECT COUNT(*) AS total FROM events')
        total_events = cursor.fetchone()['total']

        cursor.execute('SELECT COUNT(*) AS total FROM registrations')
        total_registrations = cursor.fetchone()['total']

        cursor.execute('SELECT COALESCE(SUM(seats), 0) AS total_seats FROM events')
        total_seats = cursor.fetchone()['total_seats']
        total_available = max(total_seats - total_registrations, 0)

        cursor.execute(
            'SELECT COUNT(*) AS total FROM events WHERE event_date >= CURDATE()'
        )
        upcoming_events = cursor.fetchone()['total']

        # -- Most popular event --
        cursor.execute(
            'SELECT e.title, COUNT(r.id) AS reg_count '
            'FROM events e JOIN registrations r ON e.id = r.event_id '
            'GROUP BY e.id ORDER BY reg_count DESC LIMIT 1'
        )
        popular_event = cursor.fetchone()  # None if no registrations

        # -- Event-wise registration stats (also used for chart) --
        cursor.execute(
            'SELECT e.id, e.title, e.seats, COALESCE(rc.reg_count, 0) AS reg_count '
            'FROM events e '
            'LEFT JOIN (SELECT event_id, COUNT(*) AS reg_count FROM registrations GROUP BY event_id) rc '
            'ON e.id = rc.event_id '
            'ORDER BY e.event_date ASC'
        )
        event_stats = cursor.fetchall()

        # -- 5 most recent registrations --
        cursor.execute(
            'SELECT r.name, r.email, e.title AS event_title, r.registered_at '
            'FROM registrations r JOIN events e ON r.event_id = e.id '
            'ORDER BY r.registered_at DESC LIMIT 5'
        )
        recent_registrations = cursor.fetchall()

        # -- Full event list for the management table --
        cursor.execute('SELECT * FROM events ORDER BY event_date ASC')
        events = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    return render_template('admin.html',
                           events=events,
                           total_events=total_events,
                           total_registrations=total_registrations,
                           total_available=total_available,
                           upcoming_events=upcoming_events,
                           popular_event=popular_event,
                           event_stats=event_stats,
                           recent_registrations=recent_registrations)


@app.route('/admin/events/new', methods=['GET', 'POST'])
@login_required
def add_event():
    """Form to create a new event."""
    if request.method == 'POST':
        # Collect form data
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        event_date = request.form.get('event_date', '').strip()
        venue = request.form.get('venue', '').strip()
        seats = request.form.get('seats', '').strip()

        # Validate
        error = _validate_event(title, event_date, venue, seats)
        if error:
            flash(error, 'error')
            return render_template('event_form.html', editing=False,
                                   event={'title': title, 'description': description,
                                          'event_date': event_date, 'venue': venue,
                                          'seats': seats})

        # Insert into DB
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                'INSERT INTO events (title, description, event_date, venue, seats) '
                'VALUES (%s, %s, %s, %s, %s)',
                (title, description, event_date, venue, int(seats))
            )
            conn.commit()
        finally:
            cursor.close()
            conn.close()

        flash('Event created successfully.', 'success')
        return redirect(url_for('admin_dashboard'))

    # GET — show empty form
    return render_template('event_form.html', editing=False, event={})


@app.route('/admin/events/<int:event_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_event(event_id):
    """Form to edit an existing event."""
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        event_date = request.form.get('event_date', '').strip()
        venue = request.form.get('venue', '').strip()
        seats = request.form.get('seats', '').strip()

        error = _validate_event(title, event_date, venue, seats)
        if error:
            flash(error, 'error')
            return render_template('event_form.html', editing=True,
                                   event={'id': event_id, 'title': title,
                                          'description': description,
                                          'event_date': event_date, 'venue': venue,
                                          'seats': seats})

        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                'UPDATE events SET title=%s, description=%s, event_date=%s, '
                'venue=%s, seats=%s WHERE id=%s',
                (title, description, event_date, venue, int(seats), event_id)
            )
            conn.commit()
        finally:
            cursor.close()
            conn.close()

        flash('Event updated successfully.', 'success')
        return redirect(url_for('admin_dashboard'))

    # GET — fetch existing event and pre-fill the form
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('SELECT * FROM events WHERE id = %s', (event_id,))
        event = cursor.fetchone()
    finally:
        cursor.close()
        conn.close()

    if not event:
        flash('Event not found.', 'error')
        return redirect(url_for('admin_dashboard'))

    return render_template('event_form.html', editing=True, event=event)


@app.route('/admin/events/<int:event_id>/delete', methods=['POST'])
@login_required
def delete_event(event_id):
    """Delete an event by ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('DELETE FROM events WHERE id = %s', (event_id,))
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    flash('Event deleted.', 'success')
    return redirect(url_for('admin_dashboard'))


# ---------------------------------------------------------------------------
# Admin routes — registration management (all protected)
# ---------------------------------------------------------------------------

REGISTRATIONS_PER_PAGE = 10


@app.route('/admin/registrations')
@login_required
def manage_registrations():
    """List all registrations with search, filter, and pagination."""
    # Query params
    search = request.args.get('search', '').strip()
    event_filter = request.args.get('event_id', '', type=str).strip()
    page = request.args.get('page', 1, type=int)
    if page < 1:
        page = 1

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # Build WHERE clauses
        conditions = []
        params = []

        if search:
            conditions.append('(r.name LIKE %s OR r.email LIKE %s)')
            like = f'%{search}%'
            params.extend([like, like])

        if event_filter:
            try:
                event_id_int = int(event_filter)
                conditions.append('r.event_id = %s')
                params.append(event_id_int)
            except ValueError:
                flash('Invalid event filter.', 'error')
                event_filter = ''

        where = ''
        if conditions:
            where = 'WHERE ' + ' AND '.join(conditions)

        # Count total for pagination
        count_sql = (
            'SELECT COUNT(*) AS total FROM registrations r ' + where
        )
        cursor.execute(count_sql, params)
        total = cursor.fetchone()['total']

        # Fetch page of registrations joined with event title
        offset = (page - 1) * REGISTRATIONS_PER_PAGE
        data_sql = (
            'SELECT r.*, e.title AS event_title '
            'FROM registrations r '
            'JOIN events e ON r.event_id = e.id '
            + where +
            ' ORDER BY r.registered_at DESC '
            'LIMIT %s OFFSET %s'
        )
        cursor.execute(data_sql, params + [REGISTRATIONS_PER_PAGE, offset])
        registrations = cursor.fetchall()

        # Fetch all events for the filter dropdown
        cursor.execute('SELECT id, title FROM events ORDER BY title ASC')
        events = cursor.fetchall()

        total_pages = max(1, (total + REGISTRATIONS_PER_PAGE - 1) // REGISTRATIONS_PER_PAGE)
    finally:
        cursor.close()
        conn.close()

    return render_template('manage_registrations.html',
                           registrations=registrations,
                           events=events,
                           search=search,
                           event_filter=event_filter,
                           page=page,
                           total_pages=total_pages,
                           total=total)


@app.route('/admin/registrations/<int:reg_id>/delete', methods=['POST'])
@login_required
def delete_registration(reg_id):
    """Cancel / delete a student registration."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('DELETE FROM registrations WHERE id = %s', (reg_id,))
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    flash('Registration cancelled successfully.', 'success')
    return redirect(request.referrer or url_for('manage_registrations'))


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------
def _validate_registration(name, email, phone, department, year_of_study):
    """Validate student registration details."""

    if not name:
        return 'Full Name is required.'
    if len(name) < 2 or len(name) > 100:
        return 'Name must be between 2 and 100 characters.'
    if not re.match(r"^[A-Za-z ]+$", name):
        return 'Name must contain only letters and spaces.'

    if not email:
        return 'Email Address is required.'
    if len(email) > 254:
        return 'Email address is too long.'
    if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
        return 'Please enter a valid email address.'

    if not phone:
        return 'Phone Number is required.'
    if not re.match(r'^\+?\d{7,15}$', phone):
        return 'Please enter a valid phone number (7-15 digits).'

    if not department:
        return 'Department is required.'
    if len(department) > 100:
        return 'Department name is too long.'

    if not year_of_study:
        return 'Year of Study is required.'
    try:
        year_int = int(year_of_study)
        if year_int < 1 or year_int > 6:
            return 'Year of Study must be between 1 and 6.'
    except ValueError:
        return 'Year of Study must be a number.'

    return None
def _validate_event(title, event_date, venue, seats):
    if not title:
        return 'Title is required.'

    if not event_date:
        return 'Event date is required.'

    try:
        datetime.strptime(event_date, '%Y-%m-%d')
    except ValueError:
        return 'Event date must be a valid date (YYYY-MM-DD).'

    if not venue:
        return 'Venue is required.'

    try:
        seats_int = int(seats)
        if seats_int <= 0:
            return 'Seats must be a positive integer.'
    except (ValueError, TypeError):
        return 'Seats must be a positive integer.'

    return None
# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    debug_mode = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    app.run(host='0.0.0.0', port=5000, debug=debug_mode)
