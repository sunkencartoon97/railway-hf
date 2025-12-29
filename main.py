from flask import Flask, render_template, jsonify, request, redirect, url_for, session, make_response
import pymysql.cursors
from datetime import date, datetime, timedelta, time
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import ctypes
import os
import random
import folium 
import re 
import io 
from xhtml2pdf import pisa
from dotenv import load_dotenv

# --- CUSTOM MODULES ---
from db_utils import get_db_connection
from security_utils import validate_register_input, validate_booking_input, generate_csrf_token, csrf_protected
from email_utils import init_mail, send_reset_email, send_ticket_email

# --- 1. SETUP ---
load_dotenv()
app = Flask(__name__, template_folder='templates', static_folder='static')
app.secret_key = os.getenv('SECRET_KEY', 'super_secret_key_for_session_management')

# Initialize Email
init_mail(app)

# --- INJECT CSRF TOKEN ---
@app.context_processor
def inject_csrf_token():
    return dict(csrf_token=generate_csrf_token())

# --- 2. LOAD C++ BRAIN ---
base_dir = os.path.abspath(os.path.dirname(__file__))
lib_path_win = os.path.join(base_dir, "core_logic", "core_logic.dll")
lib_path_nix = os.path.join(base_dir, "core_logic", "core_logic.so")

core_lib = None
try:
    if os.path.exists(lib_path_win):
        core_lib = ctypes.CDLL(lib_path_win)
        print(f"SUCCESS: C++ Logic Loaded from {lib_path_win}")
    elif os.path.exists(lib_path_nix):
        core_lib = ctypes.CDLL(lib_path_nix)
        print(f"SUCCESS: C++ Logic Loaded from {lib_path_nix}")
    else:
        print("---!!! CRITICAL: C++ LIBRARY NOT FOUND !!!---")
except Exception as e:
    print(f"---!!! CRITICAL: C++ LOAD FAILED: {e} !!!---")

# --- 3. C++ INTERFACE ---
class BookingResult(ctypes.Structure):
    _fields_ = [("seat_id", ctypes.c_int),
                ("status", ctypes.c_char * 5),
                ("seat_number", ctypes.c_char * 10),
                ("berth_type", ctypes.c_char * 15)]

if core_lib:
    core_lib.find_seats_batch.argtypes = [
        ctypes.c_int, ctypes.c_int,
        ctypes.POINTER(ctypes.c_int), ctypes.c_int,
        ctypes.POINTER(ctypes.c_int), ctypes.c_int,
        ctypes.c_int, ctypes.c_int,
        ctypes.POINTER(ctypes.c_char_p),
        ctypes.POINTER(BookingResult)
    ]
    core_lib.find_seats_batch.restype = None
    core_lib.clear_graph.restype = None
    core_lib.build_graph_with_time.restype = None
    core_lib.build_graph_with_time.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_int]
    core_lib.find_fastest_path.restype = ctypes.c_char_p
    core_lib.find_fastest_path.argtypes = [ctypes.c_char_p, ctypes.c_char_p]

# --- HELPER FUNCTIONS ---
def format_timedelta_to_ampm(td_obj):
    if not isinstance(td_obj, timedelta): return str(td_obj) 
    try:
        total_seconds = int(td_obj.total_seconds())
        hours, remainder = divmod(total_seconds, 3600)
        minutes, _ = divmod(remainder, 60)
        return (datetime(1900, 1, 1, hours, minutes)).strftime("%I:%M %p")
    except Exception: return str(td_obj) 

def calculate_trip_details(dep_delta, arr_delta, journey_date_str):
    if not isinstance(dep_delta, timedelta) or not isinstance(arr_delta, timedelta):
        return {"duration": "N/A", "reporting_time": "N/A", "arrival_date": str(journey_date_str)}
    
    dep_secs = dep_delta.total_seconds()
    arr_secs = arr_delta.total_seconds()
    
    if arr_secs < dep_secs:
        arr_secs += 86400 
        arrival_text = "Next Day"
    else:
        arrival_text = str(journey_date_str)

    diff_secs = arr_secs - dep_secs
    hours = int(diff_secs // 3600)
    minutes = int((diff_secs % 3600) // 60)
    duration_str = f"{hours}h {minutes}m"

    rep_secs = dep_secs - 1800 
    if rep_secs < 0: rep_secs += 86400 
    rep_hours, rep_rem = divmod(int(rep_secs), 3600)
    rep_mins, _ = divmod(rep_rem, 60)
    reporting_str = (datetime(1900, 1, 1, rep_hours, rep_mins)).strftime("%I:%M %p")

    return {
        "duration": duration_str,
        "reporting_time": reporting_str,
        "arrival_date": arrival_text
    }

def init_system_graph():
    if not core_lib: return
    print("Initializing C++ Graph...")
    conn = get_db_connection()
    if not conn: return
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT start_station_code, end_station_code, departure_time, arrival_time FROM Routes")
        routes = cursor.fetchall()
        core_lib.clear_graph() 
        count = 0
        for r in routes:
            if r.get('departure_time') and r.get('arrival_time'):
                dep_m = int(r['departure_time'].total_seconds() // 60)
                arr_m = int(r['arrival_time'].total_seconds() // 60)
                core_lib.build_graph_with_time(r['start_station_code'].encode('utf-8'), r['end_station_code'].encode('utf-8'), dep_m, arr_m)
                count += 1
        print(f"SUCCESS: Loaded {count} routes into C++ Memory.")
    except Exception as e: 
        print(f"Graph Init Error: {e}")
    finally: 
        if conn: conn.close()

# --- MIDDLEWARE ---
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session: return redirect(url_for('login', next=request.url))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session: return redirect(url_for('login'))
        if not session.get('is_admin'): return "Access Denied", 403
        return f(*args, **kwargs)
    return decorated_function

# --- WEB ROUTES ---
@app.route("/")
def index(): return render_template("railway-index.html")
@app.route("/search")
def search(): return render_template("train-search.html")

@app.route("/login", methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        conn = get_db_connection()
        if not conn: return render_template("login.html", error="Database Error")
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT user_id, password_hash, is_admin FROM Users WHERE email = %s", (request.form['email'],))
            user = cursor.fetchone()
        finally: conn.close() 
        
        if user and check_password_hash(user['password_hash'], request.form['password']):
            if request.form.get('login_type') == 'admin' and user['is_admin']:
                session['user_id'] = user['user_id']; session['is_admin'] = 1; return redirect(url_for('admin_dashboard'))
            elif request.form.get('login_type') == 'user':
                session['user_id'] = user['user_id']; session['is_admin'] = user['is_admin']; return redirect(url_for('index'))
            else: error = "Access Denied."
        else: error = "Invalid credentials."
    return render_template("login.html", error=error)

@app.route("/logout")
def logout(): session.clear(); return redirect(url_for('index'))
@app.route("/register")
def register_page(): return render_template("register.html")
@app.route("/book-ticket")
@login_required 
def book_ticket_form(): return render_template("book-ticket.html")
@app.route("/payment")
@login_required
def payment_page(): return render_template("payment.html")
@app.route("/pnr")
def pnr(): return render_template("pnr-status.html")

@app.route("/seat-booking")
@login_required
def seat_booking():
    pnr = request.args.get('pnr')
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT b.*, t.train_name, t.departure_time, t.arrival_time, b.journey_date
        FROM Bookings b JOIN Trains t ON b.train_number = t.train_number
        WHERE b.pnr_number = %s AND b.user_id = %s
    """, (pnr, session.get('user_id')))
    booking = cursor.fetchone()
    if not booking: conn.close(); return "Booking not found.", 404

    cursor.execute("""
        SELECT p.name, p.age, p.gender, ti.status, ti.seat_number, ti.berth_type, c.coach_name
        FROM Passengers p JOIN Tickets ti ON p.passenger_id = ti.passenger_id
        LEFT JOIN Seats s ON ti.seat_id = s.seat_id LEFT JOIN Coaches c ON s.coach_id = c.coach_id
        WHERE p.pnr_number = %s ORDER BY p.passenger_id
    """, (pnr,))
    passengers = cursor.fetchall()
    conn.close()

    details = calculate_trip_details(booking['departure_time'], booking['arrival_time'], str(booking['journey_date']))
    booking['departure_time'] = format_timedelta_to_ampm(booking.get('departure_time'))
    booking['arrival_time'] = format_timedelta_to_ampm(booking.get('arrival_time'))
    booking['journey_date'] = str(booking['journey_date'])
    
    return render_template("seat-booking.html", booking=booking, passengers=passengers, details=details)

@app.route("/manage-bookings")
@login_required
def manage_bookings():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT b.pnr_number, b.journey_date, b.total_fare, b.booking_status, t.train_name, t.train_number 
        FROM Bookings b JOIN Trains t ON b.train_number = t.train_number 
        WHERE b.user_id = %s ORDER BY b.journey_date DESC
    """, (session['user_id'],))
    bookings = cursor.fetchall()
    conn.close()
    return render_template("manage-bookings.html", bookings=bookings)

@app.route("/download_ticket/<pnr>")
@login_required
def download_ticket(pnr):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT b.*, t.train_name, t.departure_time, t.arrival_time, b.journey_date
        FROM Bookings b JOIN Trains t ON b.train_number = t.train_number
        WHERE b.pnr_number = %s AND b.user_id = %s
    """, (pnr, session.get('user_id')))
    booking = cursor.fetchone()
    if not booking: conn.close(); return "Booking not found", 404

    cursor.execute("""
        SELECT p.name, p.age, p.gender, ti.status, ti.seat_number, ti.berth_type, c.coach_name
        FROM Passengers p JOIN Tickets ti ON p.passenger_id = ti.passenger_id
        LEFT JOIN Seats s ON ti.seat_id = s.seat_id LEFT JOIN Coaches c ON s.coach_id = c.coach_id
        WHERE p.pnr_number = %s ORDER BY p.passenger_id
    """, (pnr,))
    passengers = cursor.fetchall()
    conn.close()

    details = calculate_trip_details(booking['departure_time'], booking['arrival_time'], str(booking['journey_date']))
    booking['departure_time'] = format_timedelta_to_ampm(booking.get('departure_time'))
    booking['arrival_time'] = format_timedelta_to_ampm(booking.get('arrival_time'))
    booking['journey_date'] = str(booking['journey_date'])

    html = render_template('ticket_pdf.html', booking=booking, passengers=passengers, details=details)
    pdf_buffer = io.BytesIO()
    pisa_status = pisa.CreatePDF(io.BytesIO(html.encode('utf-8')), dest=pdf_buffer)
    if pisa_status.err: return "Error generating PDF", 500
        
    pdf_buffer.seek(0)
    response = make_response(pdf_buffer.read())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'attachment; filename=Ticket_{pnr}.pdf'
    return response

# --- ADMIN ROUTES ---
@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) as c FROM Bookings WHERE DATE(booked_on) = CURDATE()")
    today = cursor.fetchone()['c']
    cursor.execute("SELECT SUM(total_fare) as r FROM Bookings WHERE booking_status IN ('CONFIRMED', 'PENDING')")
    rev = cursor.fetchone()['r'] or 0
    cursor.execute("SELECT COUNT(*) as u FROM Users")
    users = cursor.fetchone()['u']
    conn.close()
    return render_template("admin-dashboard.html", stats={'bookings_today': today, 'total_revenue': rev, 'total_users': users})

@app.route("/admin/stations", methods=['GET', 'POST'])
@admin_required
def manage_stations():
    conn = get_db_connection(); cursor = conn.cursor()
    if request.method == 'POST':
        try:
            cursor.execute("INSERT INTO Stations (station_code, station_name, latitude, longitude) VALUES (%s, %s, %s, %s)",
                           (request.form['station_code'], request.form['station_name'], request.form['latitude'], request.form['longitude']))
            conn.commit()
        except Exception as e: print(f"Error: {e}")
    cursor.execute("SELECT * FROM Stations")
    stations = cursor.fetchall()
    conn.close()
    return render_template("admin/manage-stations.html", stations=stations)

@app.route("/admin/stations/delete/<code>")
@admin_required
def delete_station(code):
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute("DELETE FROM Stations WHERE station_code = %s", (code,)); conn.commit(); conn.close()
    return redirect(url_for('manage_stations'))

@app.route("/admin/routes", methods=['GET', 'POST'])
@admin_required
def manage_routes():
    conn = get_db_connection(); cursor = conn.cursor()
    if request.method == 'POST':
        try:
            cursor.execute("INSERT INTO Routes (start_station_code, end_station_code, distance_km, departure_time, arrival_time) VALUES (%s, %s, %s, %s, %s)",
                           (request.form['start_station'], request.form['end_station'], request.form['distance'], request.form['departure_time'], request.form['arrival_time']))
            conn.commit(); init_system_graph() 
        except Exception as e: print(f"Error: {e}")
    cursor.execute("SELECT * FROM Routes"); routes = cursor.fetchall(); conn.close()
    return render_template("admin/manage-routes.html", routes=routes)

@app.route("/admin/routes/delete/<int:route_id>")
@admin_required
def delete_route(route_id):
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute("DELETE FROM Routes WHERE route_id = %s", (route_id,)); conn.commit(); init_system_graph(); conn.close()
    return redirect(url_for('manage_routes'))

@app.route("/admin/trains", methods=['GET', 'POST'])
@admin_required
def manage_trains():
    conn = get_db_connection(); cursor = conn.cursor()
    if request.method == 'POST':
        try:
            cursor.execute("INSERT INTO Trains (train_number, train_name, base_fare, departure_time, arrival_time) VALUES (%s, %s, %s, %s, %s)",
                           (request.form['train_number'], request.form['train_name'], request.form['base_fare'], request.form['departure_time'], request.form['arrival_time']))
            conn.commit()
        except Exception as e: print(f"Train Error: {e}")
    cursor.execute("SELECT * FROM Trains"); trains = cursor.fetchall(); conn.close()
    return render_template("admin/manage-trains.html", trains=trains)

@app.route("/admin/trains/delete/<number>")
@admin_required
def delete_train(number):
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute("DELETE FROM Trains WHERE train_number = %s", (number,)); conn.commit(); conn.close()
    return redirect(url_for('manage_trains'))

@app.route("/admin/coaches", methods=['GET', 'POST'])
@admin_required
def manage_coaches():
    conn = get_db_connection(); cursor = conn.cursor()
    if request.method == 'POST':
        try:
            cursor.execute("INSERT INTO Coaches (train_number, coach_name, coach_class, total_berths, total_rac_seats) VALUES (%s, %s, %s, %s, %s)",
                           (request.form['train_number'], request.form['coach_name'], request.form['coach_class'], request.form['total_berths'], request.form.get('total_rac_seats', 0)))
            conn.commit()
        except Exception as e: print(f"Coach Error: {e}")
    cursor.execute("SELECT train_number, train_name FROM Trains"); trains = cursor.fetchall()
    cursor.execute("""
        SELECT c.coach_id, c.coach_name, c.coach_class, c.total_berths, c.total_rac_seats, t.train_name, 
               (SELECT COUNT(*) FROM Seats s WHERE s.coach_id = c.coach_id) as seats_generated
        FROM Coaches c JOIN Trains t ON c.train_number = t.train_number
    """)
    coaches = cursor.fetchall(); conn.close()
    return render_template("admin/manage-coaches.html", coaches=coaches, trains=trains)

@app.route("/admin/coaches/generate-seats/<int:coach_id>")
@admin_required
def generate_seats(coach_id):
    conn = get_db_connection(); cursor = conn.cursor()
    try:
        cursor.execute("SELECT total_berths, total_rac_seats, coach_class FROM Coaches WHERE coach_id=%s", (coach_id,))
        coach = cursor.fetchone()
        if not coach: return "Coach not found", 404
        cursor.execute("SELECT COUNT(*) as c FROM Seats WHERE coach_id=%s", (coach_id,))
        if cursor.fetchone()['c'] > 0: return "Seats already exist.", 400
        seat_data = []
        for i in range(1, coach['total_berths'] + 1):
            b_type = 'Lower' if i % 8 == 1 else 'Middle' if i % 8 == 2 else 'Upper'
            seat_data.append((coach_id, str(i), b_type))
        for i in range(1, coach['total_rac_seats'] + 1):
            seat_data.append((coach_id, f"R{i}", 'RAC'))
        cursor.executemany("INSERT INTO Seats (coach_id, seat_number, berth_type) VALUES (%s, %s, %s)", seat_data)
        conn.commit()
        return redirect(url_for('manage_coaches'))
    except Exception as e: return f"Error: {e}"
    finally: conn.close()

@app.route("/admin/coaches/delete/<int:coach_id>")
@admin_required
def delete_coach(coach_id):
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute("DELETE FROM Coaches WHERE coach_id = %s", (coach_id,)); conn.commit(); conn.close()
    return redirect(url_for('manage_coaches'))

@app.route("/admin/users")
@admin_required
def view_users():
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute("SELECT user_id, username, email, is_admin FROM Users"); users = cursor.fetchall(); conn.close()
    return render_template("admin/view-users.html", users=users)

# --- API ROUTES ---
@app.route("/api/register", methods=['POST'])
@csrf_protected 
def api_register():
    data = request.get_json()
    validation_errors = validate_register_input(data)
    if validation_errors: return jsonify({"success": False, "message": " | ".join(validation_errors)}), 400
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        hashed = generate_password_hash(data['password'])
        cursor.execute("INSERT INTO Users (username, email, password_hash) VALUES (%s, %s, %s)", (data['username'], data['email'], hashed))
        conn.commit()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "message": "Email already exists" if "Duplicate" in str(e) else str(e)}), 400
    finally: conn.close()

@app.route("/api/search_trains")
def api_search_trains():
    from_s, to_s, journey_date = request.args.get('from', '').strip(), request.args.get('to', '').strip(), request.args.get('date', str(date.today()))
    path_str = "C++ Module Offline"
    if core_lib:
        try:
            res = core_lib.find_fastest_path(from_s.encode('utf-8'), to_s.encode('utf-8'))
            path_str = res.decode('utf-8')
        except: pass
    
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute("SELECT train_number, train_name, base_fare, departure_time, arrival_time FROM Trains")
    trains = cursor.fetchall(); conn.close()
    
    results = []
    for t in trains:
        random.seed(int(t['train_number']) + int(journey_date.replace('-', '')))
        occupancy_rate = random.random() 
        base_price = float(t.get('base_fare') or 0)
        final_price = base_price * (1.40 if occupancy_rate > 0.85 else 1.15 if occupancy_rate > 0.60 else 1.0)
        price_tag = "Peak Demand 🔥" if occupancy_rate > 0.85 else "Filling Fast ⚡" if occupancy_rate > 0.60 else "Standard"
        tag_color = "#ef4444" if occupancy_rate > 0.85 else "#f59e0b" if occupancy_rate > 0.60 else "#10b981"

        results.append({
            "train_number": t['train_number'], "train_name": t['train_name'],
            "departure_time": format_timedelta_to_ampm(t.get('departure_time')),
            "arrival_time": format_timedelta_to_ampm(t.get('arrival_time')),
            "base_fare": base_price, "final_fare": round(final_price, 2), "price_tag": price_tag,
            "tag_color": tag_color, "occupancy": int(occupancy_rate * 100), "fastest_path_found": path_str
        })
    random.seed(); random.shuffle(results)
    return jsonify(results[:15])

@app.route("/api/get_stations")
def api_get_stations():
    conn = get_db_connection()
    if not conn: return jsonify({"success": False}), 500
    cursor = conn.cursor()
    cursor.execute("SELECT station_code, station_name FROM Stations ORDER BY station_name")
    stations = cursor.fetchall()
    conn.close()
    return jsonify({"success": True, "stations": stations})

# --- FIXED MAP ROUTE ---
@app.route("/api/get_route_map")
def api_get_route_map():
    from_s = request.args.get('from')
    to_s = request.args.get('to')
    
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute("SELECT station_code, station_name, latitude, longitude FROM Stations")
    all_stations = {s['station_code']: s for s in cursor.fetchall()}
    cursor.execute("SELECT start_station_code, end_station_code, distance_km FROM Routes")
    all_routes = cursor.fetchall()
    conn.close()
    
    m = folium.Map(location=[22.0, 79.0], zoom_start=5, tiles="CartoDB dark_matter")
    for r in all_routes:
        s_start, s_end = all_stations.get(r['start_station_code']), all_stations.get(r['end_station_code'])
        if s_start and s_end:
            locs = [[float(s_start['latitude']), float(s_start['longitude'])], [float(s_end['latitude']), float(s_end['longitude'])]]
            folium.PolyLine(locs, color='#FF5733', weight=1.5, opacity=0.3, dash_array='5, 5').add_to(m)
    for code, s in all_stations.items():
        folium.CircleMarker(location=[float(s['latitude']), float(s['longitude'])], radius=3, color='#f97316', fill=True, fill_color='#f97316', fill_opacity=0.6, popup=s['station_name']).add_to(m)
    
    # --- CRITICAL FIX: Only run C++ if we have a search query ---
    if core_lib and from_s and to_s:
        try:
            res = core_lib.find_fastest_path(from_s.encode('utf-8'), to_s.encode('utf-8'))
            path_str = res.decode('utf-8')
            if "Fastest Path:" in path_str:
                route_codes = re.findall(r'\b[A-Z]{3,4}\b', path_str)
                blue_points = []
                for code in route_codes:
                    if code in all_stations:
                        s = all_stations[code]
                        blue_points.append([float(s['latitude']), float(s['longitude'])])
                        folium.Marker([float(s['latitude']), float(s['longitude'])], popup=f"STOP: {s['station_name']}", icon=folium.Icon(color="blue", icon="train", prefix="fa")).add_to(m)
                if len(blue_points) > 1:
                    folium.PolyLine(blue_points, color='#3b82f6', weight=5, opacity=1.0).add_to(m)
                    m.fit_bounds(blue_points)
        except Exception as e: print(f"Map Logic Error: {e}")
    
    return m._repr_html_()

@app.route("/api/book_ticket", methods=['POST'])
@login_required
@csrf_protected
def api_book_ticket():
    if not core_lib: return jsonify({"success": False, "message": "C++ Module Offline"}), 500
    data = request.get_json()
    validation_errors = validate_booking_input(data)
    if validation_errors: return jsonify({"success": False, "message": " | ".join(validation_errors)}), 400

    train_num, journey_date, passengers = data['train_number'], data['journey_date'], data['passengers']
    num_pax = len(passengers)
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT coach_id, total_berths, total_rac_seats FROM Coaches WHERE train_number=%s AND coach_class='Sleeper' LIMIT 1", (train_num,))
        coach = cursor.fetchone()
        if not coach: return jsonify({"success": False, "message": "No 'Sleeper' coaches found."})
        coach_id, total_berths, total_rac = coach['coach_id'], coach['total_berths'], coach['total_rac_seats']

        cursor.execute("SELECT s.seat_number FROM Tickets t JOIN Seats s ON t.seat_id=s.seat_id JOIN Passengers p ON t.passenger_id=p.passenger_id JOIN Bookings b ON p.pnr_number=b.pnr_number WHERE b.train_number=%s AND b.journey_date=%s AND t.status='CNF' AND s.berth_type != 'RAC'", (train_num, journey_date))
        booked_berths_list = [int(r['seat_number']) for r in cursor.fetchall()]
        cursor.execute("SELECT s.seat_number FROM Tickets t JOIN Seats s ON t.seat_id=s.seat_id JOIN Passengers p ON t.passenger_id=p.passenger_id JOIN Bookings b ON p.pnr_number=b.pnr_number WHERE b.train_number=%s AND b.journey_date=%s AND t.status='RAC'", (train_num, journey_date))
        booked_rac_list = [int(r['seat_number'][1:]) for r in cursor.fetchall()]
        cursor.execute("SELECT COUNT(*) as c FROM Tickets t JOIN Passengers p ON t.passenger_id=p.passenger_id JOIN Bookings b ON p.pnr_number=b.pnr_number WHERE b.train_number=%s AND b.journey_date=%s AND t.status LIKE 'WL%%'", (train_num, journey_date))
        current_wl_count = cursor.fetchone()['c']

        BerthArr, RacArr = (ctypes.c_int * len(booked_berths_list)), (ctypes.c_int * len(booked_rac_list))
        berth_ptr, rac_ptr = BerthArr(*booked_berths_list), RacArr(*booked_rac_list)
        pref_bytes = [p['preference'].encode('utf-8') for p in passengers]
        PrefArr, ResultArr = (ctypes.c_char_p * num_pax), (BookingResult * num_pax)
        pref_ptr, results = PrefArr(*pref_bytes), ResultArr()

        core_lib.find_seats_batch(total_berths, total_rac, berth_ptr, len(booked_berths_list), rac_ptr, len(booked_rac_list), current_wl_count, num_pax, pref_ptr, results)

        pnr = f"PNR{random.randint(10000,99999)}"
        cursor.execute("INSERT INTO Bookings (pnr_number, user_id, train_number, journey_date, booking_status, total_fare) VALUES (%s, %s, %s, %s, 'PENDING', %s)", 
                       (pnr, session['user_id'], train_num, journey_date, data['total_fare']))
        
        for i in range(num_pax):
            res = results[i]
            status, seat_num, berth = res.status.decode('utf-8'), res.seat_number.decode('utf-8'), res.berth_type.decode('utf-8')
            real_seat_id = None
            if status == "CNF" or status == "RAC":
                cursor.execute("SELECT seat_id FROM Seats WHERE coach_id=%s AND seat_number=%s", (coach_id, seat_num))
                s_row = cursor.fetchone()
                if s_row: real_seat_id = s_row['seat_id']

            cursor.execute("INSERT INTO Passengers (pnr_number, name, age, gender, seat_class) VALUES (%s, %s, %s, %s, 'Sleeper')", 
                           (pnr, passengers[i]['name'], passengers[i]['age'], passengers[i]['gender']))
            pid = cursor.lastrowid
            cursor.execute("INSERT INTO Tickets (passenger_id, seat_id, status, seat_class, berth_type, seat_number) VALUES (%s, %s, %s, 'Sleeper', %s, %s)", 
                           (pid, real_seat_id, status, berth, seat_num)) 

        conn.commit()
        
        # --- SEND TICKET EMAIL ---
        cursor.execute("SELECT email FROM Users WHERE user_id=%s", (session['user_id'],))
        user_email = cursor.fetchone()['email']
        
        booking_data = {'pnr_number': pnr, 'train_number': train_num, 'journey_date': journey_date, 'total_fare': data['total_fare']}
        cursor.execute("SELECT train_name, departure_time, arrival_time FROM Trains WHERE train_number=%s", (train_num,))
        t_info = cursor.fetchone()
        booking_data.update(t_info)

        details = calculate_trip_details(booking_data['departure_time'], booking_data['arrival_time'], str(journey_date))
        booking_data['departure_time'] = format_timedelta_to_ampm(booking_data.get('departure_time'))
        booking_data['arrival_time'] = format_timedelta_to_ampm(booking_data.get('arrival_time'))
        
        html_content = render_template('ticket_pdf.html', booking=booking_data, passengers=passengers, details=details)
        send_ticket_email(user_email, pnr, html_content)

        return jsonify({"success": True, "pnr": pnr})
    except Exception as e:
        conn.rollback()
        print(f"Booking Error: {e}")
        return jsonify({"success": False, "message": str(e)}), 500
    finally: conn.close()

@app.route("/api/confirm_payment", methods=['POST'])
@login_required
def api_confirm_payment():
    pnr = request.get_json().get('pnr')
    if not pnr: return jsonify({"success": False, "message": "No PNR provided."}), 400
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("UPDATE Bookings SET booking_status='CONFIRMED' WHERE pnr_number=%s AND user_id=%s AND booking_status='PENDING'", (pnr, session['user_id']))
            if cursor.rowcount == 0:
                return jsonify({"success": False, "message": "Booking not found or already confirmed."}), 404
        conn.commit()
        return jsonify({"success": True, "pnr": pnr})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally: conn.close()

@app.route("/api/cancel_ticket", methods=['POST'])
@login_required
def api_cancel():
    pnr = request.get_json().get('pnr_number')
    user_id = session['user_id']
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT train_number, journey_date, booking_status FROM Bookings WHERE pnr_number=%s AND user_id=%s", (pnr, user_id))
            booking = cursor.fetchone()
            if not booking or booking['booking_status'] == 'CANCELLED':
                return jsonify({"success": False, "message": "Booking already cancelled or not found."})
            train_num, j_date = booking['train_number'], booking['journey_date']
            cursor.execute("SELECT t.ticket_id, t.seat_id, t.status, s.berth_type FROM Tickets t LEFT JOIN Seats s ON t.seat_id = s.seat_id JOIN Passengers p ON t.passenger_id = p.passenger_id WHERE p.pnr_number = %s", (pnr,))
            tickets_to_cancel = cursor.fetchall()
            cursor.execute("UPDATE Bookings SET booking_status='CANCELLED' WHERE pnr_number=%s", (pnr,))
            freed_berths, freed_rac_seats = [], []
            for ticket in tickets_to_cancel:
                cursor.execute("UPDATE Tickets SET status='CANCELLED', seat_id=NULL WHERE ticket_id=%s", (ticket['ticket_id'],))
                if ticket['status'] == 'CNF' and ticket['berth_type'] != 'RAC': freed_berths.append(ticket['seat_id'])
                elif ticket['status'] == 'RAC' or (ticket['status'] == 'CNF' and ticket['berth_type'] == 'RAC'): freed_rac_seats.append(ticket['seat_id'])
            for seat_id in freed_berths:
                cursor.execute("SELECT t.ticket_id, t.seat_id as rac_seat_id FROM Tickets t JOIN Passengers p ON t.passenger_id=p.passenger_id JOIN Bookings b ON p.pnr_number=b.pnr_number WHERE b.train_number=%s AND b.journey_date=%s AND t.status='RAC' ORDER BY t.ticket_id ASC LIMIT 1", (train_num, j_date))
                rac_candidate = cursor.fetchone()
                if rac_candidate:
                    cursor.execute("UPDATE Tickets SET status='CNF', seat_id=%s WHERE ticket_id=%s", (seat_id, rac_candidate['ticket_id']))
                    freed_rac_seats.append(rac_candidate['rac_seat_id'])
            for seat_id in freed_rac_seats:
                cursor.execute("SELECT t.ticket_id FROM Tickets t JOIN Passengers p ON t.passenger_id=p.passenger_id JOIN Bookings b ON p.pnr_number=b.pnr_number WHERE b.train_number=%s AND b.journey_date=%s AND t.status LIKE 'WL%%' ORDER BY t.ticket_id ASC LIMIT 1", (train_num, j_date))
                wl_candidate = cursor.fetchone()
                if wl_candidate: cursor.execute("UPDATE Tickets SET status='RAC', seat_id=%s WHERE ticket_id=%s", (seat_id, wl_candidate['ticket_id']))
        conn.commit()
        return jsonify({"success": True})
    except Exception as e: 
        conn.rollback()
        print(f"Cancel Error: {e}")
        return jsonify({"success": False, "message": str(e)}), 500
    finally: conn.close()
    
@app.route("/api/pnr_status")
def api_pnr_status():
    pnr = request.args.get('pnr')
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT b.pnr_number, b.journey_date, b.booking_status, b.total_fare, t.train_name, t.train_number, t.departure_time, t.arrival_time, p.name as passenger_name, p.age, p.gender, ti.status as ticket_status, ti.seat_number, ti.berth_type, c.coach_name
        FROM Bookings b JOIN Trains t ON b.train_number = t.train_number LEFT JOIN Passengers p ON b.pnr_number = p.pnr_number LEFT JOIN Tickets ti ON p.passenger_id = ti.passenger_id LEFT JOIN Seats s ON ti.seat_id = s.seat_id LEFT JOIN Coaches c ON s.coach_id = c.coach_id
        WHERE b.pnr_number = %s ORDER BY p.passenger_id
    """, (pnr,))
    data = cursor.fetchall()
    conn.close()
    if data: 
        for row in data:
            if isinstance(row['journey_date'], date): row['journey_date'] = str(row['journey_date'])
            row['departure_time'] = format_timedelta_to_ampm(row.get('departure_time'))
            row['arrival_time'] = format_timedelta_to_ampm(row.get('arrival_time'))
        return jsonify({"success": True, "details": data})
    return jsonify({"success": False, "message": "PNR Not Found"}), 404

@app.route("/api/get_seat_map")
def api_get_seat_map():
    train_num = request.args.get('train_number')
    date = request.args.get('date')
    if not train_num or not date: return jsonify({"success": False, "message": "Missing parameters"}), 400
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT coach_id FROM Coaches WHERE train_number=%s AND coach_class='Sleeper' LIMIT 1", (train_num,))
        coach = cursor.fetchone()
        if not coach: return jsonify({"success": False, "message": "Coach not found"})
        coach_id = coach['coach_id']
        cursor.execute("SELECT seat_id, seat_number, berth_type FROM Seats WHERE coach_id=%s ORDER BY CAST(seat_number AS UNSIGNED)", (coach_id,))
        all_seats = cursor.fetchall()
        cursor.execute("""
            SELECT t.seat_id FROM Tickets t JOIN Passengers p ON t.passenger_id = p.passenger_id JOIN Bookings b ON p.pnr_number = b.pnr_number
            WHERE b.train_number = %s AND b.journey_date = %s AND t.status IN ('CNF', 'RAC')
        """, (train_num, date))
        booked_ids = {row['seat_id'] for row in cursor.fetchall()}
        seat_map = []
        for seat in all_seats:
            status = 'booked' if seat['seat_id'] in booked_ids else 'available'
            seat_map.append({'seat_id': seat['seat_id'], 'seat_number': seat['seat_number'], 'berth_type': seat['berth_type'], 'status': status})
        return jsonify({"success": True, "seats": seat_map})
    except Exception as e: return jsonify({"success": False, "message": str(e)}), 500
    finally: conn.close()

# --- PASSWORD RECOVERY ---
@app.route("/forgot-password")
def forgot_password_page(): return render_template("forgot-password.html")

@app.route("/api/forgot-password", methods=['POST'])
def api_forgot_password():
    email = request.get_json().get('email')
    token = str(random.randint(100000, 999999))
    expiry = datetime.now() + timedelta(minutes=15)
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM Users WHERE email=%s", (email,))
        if not cursor.fetchone(): return jsonify({"success": True, "message": "If email exists, code sent."})
        cursor.execute("UPDATE Users SET reset_token=%s, token_expiry=%s WHERE email=%s", (token, expiry, email))
        conn.commit()
        
        # --- SEND REAL EMAIL ---
        if not send_reset_email(email, token):
            return jsonify({"success": False, "message": "Failed to send email."})
            
        return jsonify({"success": True})
    finally: conn.close()

@app.route("/api/reset-password", methods=['POST'])
def api_reset_password():
    data = request.get_json()
    email, token, new_pass = data['email'], data['token'], data['new_password']
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT user_id, token_expiry FROM Users WHERE email=%s AND reset_token=%s", (email, token))
        user = cursor.fetchone()
        if not user: return jsonify({"success": False, "message": "Invalid Code"})
        if user['token_expiry'] < datetime.now(): return jsonify({"success": False, "message": "Code Expired"})
        hashed = generate_password_hash(new_pass)
        cursor.execute("UPDATE Users SET password_hash=%s, reset_token=NULL, token_expiry=NULL WHERE user_id=%s", (hashed, user['user_id']))
        conn.commit()
        return jsonify({"success": True})
    finally: conn.close()

if __name__ == "__main__":
    init_system_graph()
    app.run(debug=True, host='0.0.0.0')