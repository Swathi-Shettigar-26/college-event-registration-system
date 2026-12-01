"""Create a default admin user in the database.

Usage:
    py create_admin.py [username] [password]

Defaults to ADMIN_USERNAME / ADMIN_PASSWORD from env, or admin / admin123.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), 'app', '.env'))

from werkzeug.security import generate_password_hash
import mysql.connector

username = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('ADMIN_USERNAME', 'admin')
password = sys.argv[2] if len(sys.argv) > 2 else os.environ.get('ADMIN_PASSWORD', 'admin123')

conn = mysql.connector.connect(
    host=os.environ.get('DB_HOST', 'localhost'),
    user=os.environ.get('DB_USER', 'root'),
    password=os.environ.get('DB_PASSWORD', ''),
    database=os.environ.get('DB_NAME', 'event_registration')
)
cursor = conn.cursor()
try:
    pw_hash = generate_password_hash(password)
    cursor.execute(
        'INSERT INTO admins (username, password_hash) VALUES (%s, %s) '
        'ON DUPLICATE KEY UPDATE password_hash = %s',
        (username, pw_hash, pw_hash)
    )
    conn.commit()
    print(f"Admin user '{username}' created / updated successfully.")
finally:
    cursor.close()
    conn.close()
