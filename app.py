from flask import Flask, request, redirect, jsonify, send_from_directory, session, url_for
import sqlite3
import os
import hashlib
import secrets

app = Flask(__name__, static_folder=None)
app.secret_key = secrets.token_hex(32)   # change to a fixed string in production

FILE_EXTENSIONS = ('.html', '.css', '.js', '.png', '.jpg', '.jpeg', '.webp', '.svg', '.ico')

# ─────────────────────────────────────────────
# DB HELPERS
# ─────────────────────────────────────────────

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def get_db():
    conn = sqlite3.connect('init.db')
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA journal_mode=WAL')
    return conn


def ensure_tables():
    conn = get_db()
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            name     TEXT    NOT NULL,
            email    TEXT    NOT NULL UNIQUE,
            password TEXT    NOT NULL,
            role     TEXT    NOT NULL DEFAULT 'admin'
        );

        CREATE TABLE IF NOT EXISTS customer (
            cust_code  INTEGER PRIMARY KEY AUTOINCREMENT,
            cust_name  TEXT NOT NULL,
            mobile_no  TEXT NOT NULL UNIQUE,
            email      TEXT NOT NULL UNIQUE
        );

        CREATE TABLE IF NOT EXISTS vehical (
            reg_no  TEXT PRIMARY KEY,
            model   TEXT NOT NULL,
            make    TEXT,
            colour  TEXT
        );

        CREATE TABLE IF NOT EXISTS staff (
            staff_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            staff_name TEXT NOT NULL,
            email      TEXT NOT NULL UNIQUE,
            role       TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS dealer (
            dealer_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name      TEXT NOT NULL,
            contact   TEXT NOT NULL UNIQUE,
            email     TEXT NOT NULL UNIQUE
        );

        CREATE TABLE IF NOT EXISTS transcation (
            trans_id  INTEGER PRIMARY KEY AUTOINCREMENT,
            cust_code INTEGER NOT NULL,
            reg_no    TEXT    NOT NULL,
            invoice   TEXT    NOT NULL UNIQUE,
            pay_mode  TEXT    NOT NULL
        );

        CREATE TABLE IF NOT EXISTS payment (
            pay_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            trans_id INTEGER NOT NULL,
            date     TEXT    NOT NULL,
            amount   REAL    NOT NULL
        );
    ''')
    # add make column if missing (migration)
    cols = [r['name'] for r in conn.execute("PRAGMA table_info('vehical')")]
    if 'make' not in cols:
        conn.execute('ALTER TABLE vehical ADD COLUMN make TEXT')
    conn.commit()
    conn.close()


# ─────────────────────────────────────────────
# AUTH GUARD
# ─────────────────────────────────────────────

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect('/signin.html')
        return f(*args, **kwargs)
    return decorated


# ─────────────────────────────────────────────
# STATIC FILE SERVING
# ─────────────────────────────────────────────

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect('/dashboard')
    return redirect('/signin.html')


@app.route('/dashboard')
@login_required
def dashboard():
    return send_from_directory('.', 'admin dashboard.html')


@app.route('/<path:filename>')
def serve_file(filename):
    if filename.endswith(FILE_EXTENSIONS):
        return send_from_directory('.', filename)
    return 'Not found', 404


# ─────────────────────────────────────────────
# AUTH ROUTES
# ─────────────────────────────────────────────

@app.route('/api/signup', methods=['POST'])
def api_signup():
    data = request.get_json()
    name     = (data.get('name') or '').strip()
    email    = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    role     = data.get('role') or 'admin'

    if not name or not email or not password:
        return jsonify({'ok': False, 'msg': 'All fields are required.'}), 400
    if len(password) < 6:
        return jsonify({'ok': False, 'msg': 'Password must be at least 6 characters.'}), 400

    conn = get_db()
    existing = conn.execute('SELECT id FROM users WHERE email=?', (email,)).fetchone()
    if existing:
        conn.close()
        return jsonify({'ok': False, 'msg': 'Email already registered.'}), 409

    conn.execute('INSERT INTO users (name, email, password, role) VALUES (?,?,?,?)',
                 (name, email, hash_password(password), role))
    conn.commit()
    user = conn.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
    conn.close()

    session['user_id']   = user['id']
    session['user_name'] = user['name']
    session['user_role'] = user['role']
    return jsonify({'ok': True, 'redirect': '/dashboard'})


@app.route('/api/signin', methods=['POST'])
def api_signin():
    data     = request.get_json()
    email    = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''

    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE email=? AND password=?',
                        (email, hash_password(password))).fetchone()
    conn.close()

    if not user:
        return jsonify({'ok': False, 'msg': 'Invalid email or password.'}), 401

    session['user_id']   = user['id']
    session['user_name'] = user['name']
    session['user_role'] = user['role']
    return jsonify({'ok': True, 'redirect': '/dashboard'})


@app.route('/api/signout')
def api_signout():
    session.clear()
    return redirect('/signin.html')


@app.route('/api/me')
def api_me():
    if 'user_id' not in session:
        return jsonify({'ok': False}), 401
    return jsonify({'ok': True, 'name': session['user_name'], 'role': session['user_role']})


# ─────────────────────────────────────────────
# CUSTOMER
# ─────────────────────────────────────────────

@app.route('/api/customers', methods=['GET'])
@login_required
def api_customers():
    conn = get_db()
    rows = conn.execute('SELECT * FROM customer ORDER BY cust_code DESC').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/customers', methods=['POST'])
@login_required
def api_add_customer():
    d = request.get_json()
    try:
        conn = get_db()
        conn.execute('INSERT INTO customer (cust_name, mobile_no, email) VALUES (?,?,?)',
                     (d['cust_name'], d['mobile_no'], d['email']))
        conn.commit()
        conn.close()
        return jsonify({'ok': True})
    except sqlite3.IntegrityError as e:
        return jsonify({'ok': False, 'msg': str(e)}), 409


@app.route('/api/customers/<int:cid>', methods=['DELETE'])
@login_required
def api_delete_customer(cid):
    conn = get_db()
    conn.execute('DELETE FROM customer WHERE cust_code=?', (cid,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ─────────────────────────────────────────────
# VEHICLE
# ─────────────────────────────────────────────

@app.route('/api/vehicles', methods=['GET'])
@login_required
def api_vehicles():
    conn = get_db()
    rows = conn.execute('SELECT * FROM vehical').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/vehicles', methods=['POST'])
@login_required
def api_add_vehicle():
    d = request.get_json()
    try:
        conn = get_db()
        conn.execute('INSERT INTO vehical (reg_no, model, make, colour) VALUES (?,?,?,?)',
                     (d['reg_no'], d['model'], d.get('make',''), d.get('colour','')))
        conn.commit()
        conn.close()
        return jsonify({'ok': True})
    except sqlite3.IntegrityError as e:
        return jsonify({'ok': False, 'msg': str(e)}), 409


@app.route('/api/vehicles/<reg>', methods=['DELETE'])
@login_required
def api_delete_vehicle(reg):
    conn = get_db()
    conn.execute('DELETE FROM vehical WHERE reg_no=?', (reg,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ─────────────────────────────────────────────
# STAFF
# ─────────────────────────────────────────────

@app.route('/api/staff', methods=['GET'])
@login_required
def api_staff():
    conn = get_db()
    rows = conn.execute('SELECT * FROM staff ORDER BY staff_id DESC').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/staff', methods=['POST'])
@login_required
def api_add_staff():
    d = request.get_json()
    try:
        conn = get_db()
        conn.execute('INSERT INTO staff (staff_name, email, role) VALUES (?,?,?)',
                     (d['staff_name'], d['email'], d['role']))
        conn.commit()
        conn.close()
        return jsonify({'ok': True})
    except sqlite3.IntegrityError as e:
        return jsonify({'ok': False, 'msg': str(e)}), 409


@app.route('/api/staff/<int:sid>', methods=['DELETE'])
@login_required
def api_delete_staff(sid):
    conn = get_db()
    conn.execute('DELETE FROM staff WHERE staff_id=?', (sid,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ─────────────────────────────────────────────
# DEALER
# ─────────────────────────────────────────────

@app.route('/api/dealers', methods=['GET'])
@login_required
def api_dealers():
    conn = get_db()
    rows = conn.execute('SELECT * FROM dealer ORDER BY dealer_id DESC').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/dealers', methods=['POST'])
@login_required
def api_add_dealer():
    d = request.get_json()
    try:
        conn = get_db()
        conn.execute('INSERT INTO dealer (name, contact, email) VALUES (?,?,?)',
                     (d['name'], d['contact'], d['email']))
        conn.commit()
        conn.close()
        return jsonify({'ok': True})
    except sqlite3.IntegrityError as e:
        return jsonify({'ok': False, 'msg': str(e)}), 409


@app.route('/api/dealers/<int:did>', methods=['DELETE'])
@login_required
def api_delete_dealer(did):
    conn = get_db()
    conn.execute('DELETE FROM dealer WHERE dealer_id=?', (did,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ─────────────────────────────────────────────
# TRANSACTION
# ─────────────────────────────────────────────

@app.route('/api/transactions', methods=['GET'])
@login_required
def api_transactions():
    conn = get_db()
    rows = conn.execute('SELECT * FROM transcation ORDER BY trans_id DESC').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/transactions', methods=['POST'])
@login_required
def api_add_transaction():
    d = request.get_json()
    try:
        conn = get_db()
        conn.execute('INSERT INTO transcation (cust_code, reg_no, invoice, pay_mode) VALUES (?,?,?,?)',
                     (d['cust_code'], d['reg_no'], d['invoice'], d['pay_mode']))
        conn.commit()
        conn.close()
        return jsonify({'ok': True})
    except sqlite3.IntegrityError as e:
        return jsonify({'ok': False, 'msg': str(e)}), 409


@app.route('/api/transactions/<int:tid>', methods=['DELETE'])
@login_required
def api_delete_transaction(tid):
    conn = get_db()
    conn.execute('DELETE FROM transcation WHERE trans_id=?', (tid,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ─────────────────────────────────────────────
# PAYMENT
# ─────────────────────────────────────────────

@app.route('/api/payments', methods=['GET'])
@login_required
def api_payments():
    conn = get_db()
    rows = conn.execute('SELECT * FROM payment ORDER BY pay_id DESC').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/payments', methods=['POST'])
@login_required
def api_add_payment():
    d = request.get_json()
    try:
        conn = get_db()
        conn.execute('INSERT INTO payment (trans_id, date, amount) VALUES (?,?,?)',
                     (d['trans_id'], d['date'], d['amount']))
        conn.commit()
        conn.close()
        return jsonify({'ok': True})
    except sqlite3.IntegrityError as e:
        return jsonify({'ok': False, 'msg': str(e)}), 409


@app.route('/api/payments/<int:pid>', methods=['DELETE'])
@login_required
def api_delete_payment(pid):
    conn = get_db()
    conn.execute('DELETE FROM payment WHERE pay_id=?', (pid,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ─────────────────────────────────────────────
# DASHBOARD STATS
# ─────────────────────────────────────────────

@app.route('/api/stats')
@login_required
def api_stats():
    conn = get_db()
    stats = {
        'customers':    conn.execute('SELECT COUNT(*) FROM customer').fetchone()[0],
        'vehicles':     conn.execute('SELECT COUNT(*) FROM vehical').fetchone()[0],
        'staff':        conn.execute('SELECT COUNT(*) FROM staff').fetchone()[0],
        'dealers':      conn.execute('SELECT COUNT(*) FROM dealer').fetchone()[0],
        'transactions': conn.execute('SELECT COUNT(*) FROM transcation').fetchone()[0],
        'revenue':      conn.execute('SELECT COALESCE(SUM(amount),0) FROM payment').fetchone()[0],
    }
    conn.close()
    return jsonify(stats)


# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────

if __name__ == '__main__':
    ensure_tables()
    app.run(debug=True)
