import re
from functools import wraps
from flask import request, abort, session, jsonify

EMAIL_REGEX = re.compile(r"[^@]+@[^@]+\.[^@]+")
USERNAME_REGEX = re.compile(r"^[a-zA-Z0-9_]{3,20}$") 

def validate_register_input(data):
    errors = []
    if not data.get('username') or not USERNAME_REGEX.match(data['username']):
        errors.append("Username must be 3-20 characters (letters, numbers, _ only).")
    if not data.get('email') or not EMAIL_REGEX.match(data['email']):
        errors.append("Invalid email address format.")
    if not data.get('password') or len(data['password']) < 6:
        errors.append("Password must be at least 6 characters long.")
    return errors

def validate_booking_input(data):
    errors = []
    if not str(data.get('train_number')).isdigit(): errors.append("Invalid Train Number.")
    try:
        from datetime import datetime
        journey_date = datetime.strptime(data['journey_date'], '%Y-%m-%d').date()
        if journey_date < datetime.now().date(): errors.append("You cannot book tickets in the past!")
    except: errors.append("Invalid date format.")
    if not data.get('passengers') or not isinstance(data['passengers'], list): errors.append("No passengers provided.")
    elif len(data['passengers']) > 6: errors.append("Max 6 passengers allowed per booking.")
    else:
        for p in data['passengers']:
            if not p.get('name') or len(p['name']) < 2: errors.append(f"Invalid name for passenger.")
            try:
                age = int(p.get('age'))
                if age < 1 or age > 120: errors.append(f"Invalid age: {age}")
            except: errors.append("Age must be a number.")
    return errors

def generate_csrf_token():
    if '_csrf_token' not in session:
        import secrets
        session['_csrf_token'] = secrets.token_hex(16)
    return session['_csrf_token']

def csrf_protected(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if request.method == "POST":
            token = request.headers.get('X-CSRFToken') or request.form.get('csrf_token')
            if not token or token != session.get('_csrf_token'):
                return jsonify({"success": False, "message": "Security Token Invalid (CSRF Refresh Page)"}), 403
        return f(*args, **kwargs)
    return decorated_function