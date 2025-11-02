from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3, os, datetime
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'secretkey123'
DB_PATH = 'database.db'

UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads')
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fullname TEXT,
                    email TEXT UNIQUE,
                    password TEXT,
                    role TEXT DEFAULT 'user')''')
    
    c.execute("DROP TABLE IF EXISTS orders")
    
    c.execute('''CREATE TABLE IF NOT EXISTS applications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_email TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    email TEXT,
                    gender TEXT,
                    phone TEXT,
                    position TEXT,
                    start_date TEXT,
                    address TEXT,
                    address2 TEXT,
                    message TEXT,
                    resume_filename TEXT,
                    created_at TEXT)''')

    c.execute("SELECT * FROM users WHERE email = ?", ('admin@mail.com',))
    if not c.fetchone():
        c.execute("INSERT INTO users (fullname, email, password, role) VALUES (?, ?, ?, ?)",
                  ('Admin', 'admin@mail.com', 'admin123', 'admin'))
    
    conn.commit()
    conn.close()
    print("✅ Database 'applications' (lamaran kerja) berhasil dibuat/diperbarui.")


def get_db_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@app.route('/')
def index():
    if 'user' in session:
        return render_template('index.html', user=session.get('user'))
    return redirect(url_for('login')) 

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].strip()
        password = request.form['password'].strip()
        conn = get_db_conn()
        c = conn.cursor()
        c.execute("SELECT fullname, email, role FROM users WHERE email=? AND password=?", (email, password))
        user = c.fetchone()
        conn.close()

        if user:
            session['user'] = {'fullname': user['fullname'], 'email': user['email'], 'role': user['role']}
            flash(f'Selamat datang, {user["fullname"]}!', 'success')
            if user['role'] == 'admin':
                return redirect(url_for('admin'))
            return redirect(url_for('index'))
        else:
            flash('Email atau password salah!', 'danger')
    return render_template('login.html', user=session.get('user'))


@app.route('/register', methods=['POST'])
def register():
    fullname = request.form.get('fullname', '').strip()
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '').strip()

    if not fullname or not email or not password:
        flash('Lengkapi semua field pendaftaran.', 'danger')
        return redirect(url_for('login'))

    conn = get_db_conn()
    c = conn.cursor()
    try:
        c.execute("INSERT INTO users (fullname, email, password, role) VALUES (?, ?, ?, ?)",
                  (fullname, email, password, 'user'))
        conn.commit()
        flash('Akun berhasil dibuat! Silakan login.', 'success')
    except sqlite3.IntegrityError:
        flash('Email sudah terdaftar!', 'danger')
    conn.close()
    return redirect(url_for('login'))


@app.route('/order', methods=['GET', 'POST'])
def order():
    if 'user' not in session:
        flash('Silakan login terlebih dahulu.', 'info')
        return redirect(url_for('login'))

    if request.method == 'POST':
        conn = get_db_conn()
        try:
            first_name = request.form.get('first_name')
            last_name = request.form.get('last_name')
            email = request.form.get('email')
            gender = request.form.get('gender')
            phone = f"{request.form.get('area_code')} {request.form.get('phone')}"
            position = request.form.get('position')
            start_date = request.form.get('start_date')
            address = request.form.get('address')
            address2 = request.form.get('address2')
            message = request.form.get('message')
            
            resume_filename = None
            if 'upload' in request.files:
                file = request.files['upload']
                if file.filename != '' and allowed_file(file.filename):
                    filename = secure_filename(file.filename)
                    timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
                    resume_filename = f"{timestamp}_{filename}"
                    file.save(os.path.join(app.config['UPLOAD_FOLDER'], resume_filename))
                elif file.filename != '':
                    flash('Jenis file resume tidak diizinkan (Hanya PDF, DOC, DOCX)', 'danger')

            c = conn.cursor()
            c.execute('''INSERT INTO applications (user_email, first_name, last_name, email, gender, phone, 
                                                  position, start_date, address, address2, message, resume_filename, created_at)
                         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                      (session['user']['email'], first_name, last_name, email, gender, phone,
                       position, start_date, address, address2, message, resume_filename,
                       datetime.datetime.utcnow().isoformat()))
            conn.commit()
            
            flash('Lamaran Anda telah berhasil dikirim!', 'success')

        except sqlite3.Error as e:
            conn.rollback() 
            flash(f"Database Error: {e}", 'danger') 

        finally:
            conn.close()
        
        return redirect(url_for('order'))

    return render_template('order.html', user=session.get('user'))

@app.route('/admin')
def admin():
    if 'user' not in session or session['user'].get('role') != 'admin':
        flash('Akses admin diperlukan.', 'danger')
        return redirect(url_for('login'))

    conn = get_db_conn()
    c = conn.cursor()
    try:
        c.execute("SELECT * FROM applications ORDER BY id DESC")
        applications = c.fetchall()
    except sqlite3.Error as e:
        flash(f"Gagal mengambil data lamaran: {e}", "danger")
        applications = [] 
        
    conn.close()
    
    parsed_apps = []
    for app_data in applications:
        parsed_apps.append(dict(app_data)) 
        
    return render_template('admin.html', applications=parsed_apps, user=session.get('user'))

@app.route('/logout')
def logout():
    session.clear()
    flash('Anda telah logout.', 'info')
    return redirect(url_for('login'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0')
