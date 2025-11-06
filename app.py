from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3, os, random, time, hashlib
from datetime import datetime
from functools import wraps

# --- Flask Setup ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
DB_PATH = os.path.join(BASE_DIR, "database.db")

app = Flask(__name__, template_folder=TEMPLATES_DIR)
app.config['SECRET_KEY'] = 'replace-with-a-secure-key'


# --- Helper Functions ---
def hash_password(pwd: str) -> str:
    return hashlib.sha256(pwd.encode('utf-8')).hexdigest()


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Create tables if not exist
    c.execute("""
    CREATE TABLE IF NOT EXISTS buses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bus_number TEXT,
        route_from TEXT,
        route_to TEXT,
        departure_time TEXT,
        arrival_time TEXT,
        price REAL,
        total_seats INTEGER,
        bus_type TEXT
    )""")

    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT UNIQUE,
        phone TEXT,
        password_hash TEXT,
        created_at TEXT
    )""")

    c.execute("""
    CREATE TABLE IF NOT EXISTS bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bus_id INTEGER,
        passenger_name TEXT,
        passenger_email TEXT,
        passenger_phone TEXT,
        seat_numbers TEXT,
        booking_date TEXT,
        total_amount REAL,
        pnr TEXT UNIQUE,
        user_id INTEGER
    )""")

    # Insert sample buses if table empty
    c.execute("SELECT COUNT(*) FROM buses")
    if c.fetchone()[0] == 0:
        sample_buses = [
            ("KA-01-1234", "Bangalore", "Hyderabad", "09:00", "18:00", 1200.0, 40, "AC Sleeper"),
            ("TS-09-5678", "Hyderabad", "Bangalore", "20:00", "05:00", 1150.0, 40, "Non-AC Seater"),
            ("KA-15-7777", "Bangalore", "Chennai", "07:00", "13:00", 800.0, 40, "AC Seater")
        ]
        c.executemany("""
            INSERT INTO buses (bus_number,route_from,route_to,departure_time,arrival_time,price,total_seats,bus_type)
            VALUES (?,?,?,?,?,?,?,?)
        """, sample_buses)

    conn.commit()
    conn.close()


init_db()


# --- Context processors ---
@app.context_processor
def inject_user():
    """Inject current user and role into templates"""
    user_obj = None
    if session.get('role') == 'user' and session.get('user_id'):
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT id,name,email FROM users WHERE id=?", (session['user_id'],))
        r = c.fetchone()
        conn.close()
        if r:
            user_obj = {'id': r[0], 'name': r[1], 'email': r[2]}
    return dict(current_user=user_obj, current_role=session.get('role'))


@app.context_processor
def inject_datetime():
    """Make datetime available to Jinja templates"""
    return {'datetime': datetime}


# --- Decorators ---
def user_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if session.get('role') != 'user' or not session.get('user_id'):
            flash("Please log in as passenger first.", "warning")
            return redirect(url_for('login_choice'))
        return f(*args, **kwargs)
    return wrapper


# --- ROUTES ---

@app.route('/')
def index():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM buses")
    buses = c.fetchall()
    conn.close()
    return render_template('index.html', buses=buses)


@app.route('/login')
def login_choice():
    return render_template('login_choices.html')


# ✅ Search Route — fixes BuildError
@app.route('/search', methods=['POST'])
def search_buses():
    frm = (request.form.get('from') or "").strip()
    to = (request.form.get('to') or "").strip()
    date = request.form.get('date') or None

    if not frm or not to:
        flash("Please enter both source and destination.", "warning")
        return redirect(url_for('index'))

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        SELECT id,bus_number,route_from,route_to,departure_time,arrival_time,price,total_seats
        FROM buses
        WHERE lower(route_from)=lower(?) AND lower(route_to)=lower(?)
    """, (frm, to))
    direct = c.fetchall()
    conn.close()

    return render_template('buses.html', buses=direct, from_location=frm, to_location=to, travel_date=date)


# --- USER AUTH ---
@app.route('/user/register', methods=['GET', 'POST'])
def user_register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email'].lower()
        phone = request.form['phone']
        password = hash_password(request.form['password'])

        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        try:
            c.execute("INSERT INTO users (name,email,phone,password_hash,created_at) VALUES (?,?,?,?,?)",
                      (name, email, phone, password, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            conn.commit()
            session['role'] = 'user'
            session['user_id'] = c.lastrowid
            flash("Registration successful!", "success")
            return redirect(url_for('user_dashboard'))
        except sqlite3.IntegrityError:
            flash("Email already registered!", "danger")
        finally:
            conn.close()
    return render_template('user_register.html')


@app.route('/user/login', methods=['GET', 'POST'])
def user_login():
    if request.method == 'POST':
        email = request.form['email'].lower()
        password = hash_password(request.form['password'])
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT id,name FROM users WHERE email=? AND password_hash=?", (email, password))
        user = c.fetchone()
        conn.close()
        if user:
            session['role'] = 'user'
            session['user_id'] = user[0]
            flash(f"Welcome {user[1]}!", "success")
            return redirect(url_for('user_dashboard'))
        else:
            flash("Invalid credentials!", "danger")
    return render_template('user_login.html')


@app.route('/user/logout')
def user_logout():
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for('index'))


@app.route('/user/dashboard')
@user_required
def user_dashboard():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM buses")
    buses = c.fetchall()
    conn.close()
    return render_template('user_dashboard.html', buses=buses)


# --- BOOKING ---
@app.route('/book/<int:bus_id>')
@user_required
def book(bus_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM buses WHERE id=?", (bus_id,))
    bus = c.fetchone()
    c.execute("SELECT seat_numbers FROM bookings WHERE bus_id=?", (bus_id,))
    booked = []
    for row in c.fetchall():
        if row[0]:
            booked.extend(row[0].split(','))
    conn.close()
    return render_template('book.html', bus=bus, booked_seats=booked)


@app.route('/confirm_booking', methods=['POST'])
@user_required
def confirm_booking():
    bus_id = request.form['bus_id']
    seats = request.form['seats']
    if not seats:
        flash("No seats selected!", "warning")
        return redirect(url_for('book', bus_id=bus_id))

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT price FROM buses WHERE id=?", (bus_id,))
    price = c.fetchone()[0]
    c.execute("SELECT name,email,phone FROM users WHERE id=?", (session['user_id'],))
    user = c.fetchone()
    pnr = f"PNR{random.randint(100000,999999)}"
    total_amount = len(seats.split(',')) * price
    c.execute("""INSERT INTO bookings 
                 (bus_id,passenger_name,passenger_email,passenger_phone,seat_numbers,booking_date,total_amount,pnr,user_id)
                 VALUES (?,?,?,?,?,?,?,?,?)""",
              (bus_id, user[0], user[1], user[2], seats,
               datetime.now().strftime("%Y-%m-%d %H:%M:%S"), total_amount, pnr, session['user_id']))
    conn.commit()
    conn.close()
    flash("Booking successful!", "success")
    return redirect(url_for('ticket', pnr=pnr))


@app.route('/ticket/<pnr>')
def ticket(pnr):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""SELECT b.pnr,b.passenger_name,b.passenger_email,b.seat_numbers,b.booking_date,b.total_amount,
                 bus.bus_number,bus.route_from,bus.route_to
                 FROM bookings b JOIN buses bus ON b.bus_id = bus.id WHERE b.pnr=?""", (pnr,))
    booking = c.fetchone()
    conn.close()
    return render_template('ticket.html', booking=booking)


# --- DRIVER & ADMIN ---
@app.route('/driver/login', methods=['GET', 'POST'])
def driver_login():
    if request.method == 'POST':
        user = request.form.get('username')
        pwd = request.form.get('password')
        if user == "driver1" and pwd == "driverpass":
            session['role'] = 'driver'
            flash("Driver login successful!", "success")
            return redirect(url_for('driver_dashboard'))
        else:
            flash("Invalid credentials!", "danger")
    return render_template('driver_login.html')


@app.route('/driver/dashboard')
def driver_dashboard():
    return render_template('driver_dashboard.html')


@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        user = request.form['username']
        pwd = request.form['password']
        if user == 'admin' and pwd == 'admin123':
            session['role'] = 'admin'
            flash("Admin login successful!", "success")
            return redirect(url_for('index'))
        else:
            flash("Invalid admin credentials!", "danger")
    return render_template('admin_login.html')


# --- TRACK PAGE ---
@app.route('/track')
def track():
    return render_template('track.html')


# --- MAIN ---
if __name__ == '__main__':
    app.run(debug=True)
