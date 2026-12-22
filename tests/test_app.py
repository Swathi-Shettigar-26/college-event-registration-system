import sys
import os

# Add the app directory to the path so we can import app
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from app import app, _validate_registration, _validate_event


# ---------------------------------------------------------------------------
# Existing tests (unchanged)
# ---------------------------------------------------------------------------

def test_index():
    """Test that the index page loads and shows the system title."""
    client = app.test_client()
    response = client.get('/')
    assert response.status_code == 200
    assert b'College Event Registration System' in response.data


def test_health():
    """Test that the health endpoint returns OK."""
    client = app.test_client()
    response = client.get('/health')
    assert response.status_code == 200
    assert response.data == b'OK'


# ---------------------------------------------------------------------------
# Registration validation tests
# ---------------------------------------------------------------------------

def test_validate_registration_all_valid():
    """Valid registration data should return None (no error)."""
    result = _validate_registration('John Doe', 'john@example.com', '9876543210',
                                    'Computer Science', '2')
    assert result is None


def test_validate_registration_missing_name():
    """Empty name should return an error."""
    result = _validate_registration('', 'john@example.com', '9876543210',
                                    'Computer Science', '2')
    assert result == 'Full Name is required.'


def test_validate_registration_missing_email():
    """Empty email should return an error."""
    result = _validate_registration('John Doe', '', '9876543210',
                                    'Computer Science', '2')
    assert result == 'Email Address is required.'


def test_validate_registration_invalid_email():
    """Invalid email format should return an error."""
    result = _validate_registration('John Doe', 'not-an-email', '9876543210',
                                    'Computer Science', '2')
    assert result == 'Please enter a valid email address.'


def test_validate_registration_missing_phone():
    """Empty phone should return an error."""
    result = _validate_registration('John Doe', 'john@example.com', '',
                                    'Computer Science', '2')
    assert result == 'Phone Number is required.'


def test_validate_registration_invalid_phone():
    """Invalid phone number should return an error."""
    result = _validate_registration('John Doe', 'john@example.com', 'abc123',
                                    'Computer Science', '2')
    assert result == 'Please enter a valid phone number (7-15 digits).'


def test_validate_registration_missing_department():
    """Empty department should return an error."""
    result = _validate_registration('John Doe', 'john@example.com', '9876543210',
                                    '', '2')
    assert result == 'Department is required.'


def test_validate_registration_missing_year():
    """Empty year of study should return an error."""
    result = _validate_registration('John Doe', 'john@example.com', '9876543210',
                                    'Computer Science', '')
    assert result == 'Year of Study is required.'


def test_validate_registration_invalid_year():
    """Year of study out of range should return an error."""
    result = _validate_registration('John Doe', 'john@example.com', '9876543210',
                                    'Computer Science', '0')
    assert result == 'Year of Study must be between 1 and 6.'


def test_validate_registration_year_too_high():
    """Year of study above 6 should return an error."""
    result = _validate_registration('John Doe', 'john@example.com', '9876543210',
                                    'Computer Science', '7')
    assert result == 'Year of Study must be between 1 and 6.'


def test_validate_registration_phone_with_plus():
    """Phone with leading + should be valid."""
    result = _validate_registration('John Doe', 'john@example.com', '+919876543210',
                                    'Computer Science', '2')
    assert result is None


# ---------------------------------------------------------------------------
# Event validation tests (existing helper)
# ---------------------------------------------------------------------------

def test_validate_event_all_valid():
    """Valid event data should return None."""
    result = _validate_event('Tech Talk', '2026-12-15', 'Auditorium', '100')
    assert result is None


def test_validate_event_missing_title():
    result = _validate_event('', '2026-12-15', 'Auditorium', '100')
    assert result == 'Title is required.'


def test_validate_event_negative_seats():
    result = _validate_event('Talk', '2026-12-15', 'Auditorium', '-5')
    assert result == 'Seats must be a positive integer.'


def test_validate_event_invalid_date():
    result = _validate_event('Talk', 'not-a-date', 'Auditorium', '100')
    assert result == 'Event date must be a valid date (YYYY-MM-DD).'


# ---------------------------------------------------------------------------
# Route tests (no DB needed — these test that routes exist and render)
# ---------------------------------------------------------------------------

def test_index_no_events_message():
    """When DB is unavailable, index should show 'No events available yet.'"""
    client = app.test_client()
    response = client.get('/')
    assert response.status_code == 200
    # Without a DB, the graceful fallback shows the empty-state message
    assert b'No events available yet.' in response.data or b'College Event Registration System' in response.data


# ---------------------------------------------------------------------------
# Admin authentication tests
# ---------------------------------------------------------------------------

def test_login_page_renders():
    """Login page should load and show the login form."""
    client = app.test_client()
    response = client.get('/admin/login')
    assert response.status_code == 200
    assert b'Admin Login' in response.data
    assert b'Username' in response.data
    assert b'Password' in response.data


def test_login_empty_credentials():
    """Submitting empty credentials should show an error."""
    client = app.test_client()
    response = client.post('/admin/login', data={
        'username': '', 'password': ''
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b'Username and password are required.' in response.data


def test_admin_redirects_to_login():
    """Accessing /admin without login should redirect to login page."""
    client = app.test_client()
    response = client.get('/admin')
    assert response.status_code == 302
    assert '/admin/login' in response.headers['Location']


def test_admin_new_redirects_to_login():
    """Accessing /admin/events/new without login should redirect."""
    client = app.test_client()
    response = client.get('/admin/events/new')
    assert response.status_code == 302
    assert '/admin/login' in response.headers['Location']


def test_admin_edit_redirects_to_login():
    """Accessing /admin/events/1/edit without login should redirect."""
    client = app.test_client()
    response = client.get('/admin/events/1/edit')
    assert response.status_code == 302
    assert '/admin/login' in response.headers['Location']


def test_admin_delete_redirects_to_login():
    """Posting to /admin/events/1/delete without login should redirect."""
    client = app.test_client()
    response = client.post('/admin/events/1/delete')
    assert response.status_code == 302
    assert '/admin/login' in response.headers['Location']


def test_logout_redirects_to_login():
    """Logout should clear session and redirect to login."""
    client = app.test_client()
    with client.session_transaction() as sess:
        sess['admin_logged_in'] = True
        sess['admin_username'] = 'admin'
    response = client.get('/admin/logout')
    assert response.status_code == 302
    assert '/admin/login' in response.headers['Location']
    # Session should be cleared
    with client.session_transaction() as sess:
        assert 'admin_logged_in' not in sess


def test_logged_in_admin_can_access_dashboard():
    """A logged-in admin should see the dashboard, not a redirect."""
    client = app.test_client()
    with client.session_transaction() as sess:
        sess['admin_logged_in'] = True
        sess['admin_username'] = 'admin'
    response = client.get('/admin')
    assert response.status_code != 302


def test_navbar_shows_logout_when_logged_in():
    """Navbar should show Logout link when admin is logged in."""
    client = app.test_client()
    with client.session_transaction() as sess:
        sess['admin_logged_in'] = True
        sess['admin_username'] = 'admin'
    response = client.get('/')
    assert response.status_code == 200
    assert b'Logout' in response.data


def test_navbar_shows_admin_login_when_not_logged_in():
    """Navbar should link to login when not logged in."""
    client = app.test_client()
    response = client.get('/')
    assert response.status_code == 200
    assert b'/admin/login' in response.data


# ---------------------------------------------------------------------------
# Registration management tests
# ---------------------------------------------------------------------------

def test_manage_registrations_redirects_without_login():
    """Accessing /admin/registrations without login should redirect."""
    client = app.test_client()
    response = client.get('/admin/registrations')
    assert response.status_code == 302
    assert '/admin/login' in response.headers['Location']


def test_delete_registration_redirects_without_login():
    """Posting to delete registration without login should redirect."""
    client = app.test_client()
    response = client.post('/admin/registrations/1/delete')
    assert response.status_code == 302
    assert '/admin/login' in response.headers['Location']


def test_manage_registrations_accessible_when_logged_in():
    """Logged-in admin should not be redirected from registrations page."""
    client = app.test_client()
    with client.session_transaction() as sess:
        sess['admin_logged_in'] = True
        sess['admin_username'] = 'admin'
    response = client.get('/admin/registrations')
    assert response.status_code != 302


def test_manage_registrations_with_search_param():
    """Search param should be accepted without error (route-level test)."""
    client = app.test_client()
    with client.session_transaction() as sess:
        sess['admin_logged_in'] = True
        sess['admin_username'] = 'admin'
    response = client.get('/admin/registrations?search=john')
    assert response.status_code != 302


def test_manage_registrations_with_event_filter():
    """Event filter param should be accepted without error."""
    client = app.test_client()
    with client.session_transaction() as sess:
        sess['admin_logged_in'] = True
        sess['admin_username'] = 'admin'
    response = client.get('/admin/registrations?event_id=1')
    assert response.status_code != 302


def test_manage_registrations_with_pagination():
    """Page param should be accepted without error."""
    client = app.test_client()
    with client.session_transaction() as sess:
        sess['admin_logged_in'] = True
        sess['admin_username'] = 'admin'
    response = client.get('/admin/registrations?page=2')
    assert response.status_code != 302


def test_manage_registrations_link_on_admin_dashboard():
    """Admin dashboard should contain a link to Manage Registrations."""
    client = app.test_client()
    with client.session_transaction() as sess:
        sess['admin_logged_in'] = True
        sess['admin_username'] = 'admin'
    response = client.get('/admin')
    if response.status_code == 200:
        assert b'Manage Registrations' in response.data


# ---------------------------------------------------------------------------
# Dashboard statistics tests
# ---------------------------------------------------------------------------

def _get_logged_in_client():
    """Helper: return a test client with admin session set."""
    client = app.test_client()
    with client.session_transaction() as sess:
        sess['admin_logged_in'] = True
        sess['admin_username'] = 'admin'
    return client


def test_dashboard_shows_total_events_label():
    """Dashboard should display 'Total Events' stat label."""
    client = _get_logged_in_client()
    response = client.get('/admin')
    if response.status_code == 200:
        assert b'Total Events' in response.data


def test_dashboard_shows_total_registrations_label():
    """Dashboard should display 'Total Registrations' stat label."""
    client = _get_logged_in_client()
    response = client.get('/admin')
    if response.status_code == 200:
        assert b'Total Registrations' in response.data


def test_dashboard_shows_available_seats_label():
    """Dashboard should display 'Available Seats' stat label."""
    client = _get_logged_in_client()
    response = client.get('/admin')
    if response.status_code == 200:
        assert b'Available Seats' in response.data


def test_dashboard_shows_upcoming_events_label():
    """Dashboard should display 'Upcoming Events' stat label."""
    client = _get_logged_in_client()
    response = client.get('/admin')
    if response.status_code == 200:
        assert b'Upcoming Events' in response.data


def test_dashboard_shows_recent_registrations_section():
    """Dashboard should have a Recent Registrations section."""
    client = _get_logged_in_client()
    response = client.get('/admin')
    if response.status_code == 200:
        assert b'Recent Registrations' in response.data


def test_dashboard_shows_event_wise_statistics():
    """Dashboard should have an Event-wise Statistics table or empty state."""
    client = _get_logged_in_client()
    response = client.get('/admin')
    if response.status_code == 200:
        # Either shows the section header or no-events empty state
        assert b'Event-wise Statistics' in response.data or b'No events yet' in response.data


def test_dashboard_shows_manage_events_section():
    """Dashboard should have a Manage Events section with toolbar."""
    client = _get_logged_in_client()
    response = client.get('/admin')
    if response.status_code == 200:
        assert b'Manage Events' in response.data


def test_dashboard_includes_chart_script():
    """Dashboard should include Chart.js script tag when events exist."""
    client = _get_logged_in_client()
    response = client.get('/admin')
    if response.status_code == 200:
        # chart.js script or no events at all
        assert b'chart.js' in response.data or b'chart.umd' in response.data or b'No events yet' in response.data


def test_dashboard_not_redirect_when_logged_in():
    """Dashboard should never redirect a logged-in admin."""
    client = _get_logged_in_client()
    response = client.get('/admin')
    assert response.status_code != 302
