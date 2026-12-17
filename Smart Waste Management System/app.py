from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3, os
from werkzeug.utils import secure_filename
from datetime import datetime

app = Flask(__name__)
app.secret_key = "waste-secret-123"
UPLOAD_FOLDER = "static/uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# --- DATABASE SETUP ---
def get_db():
    conn = sqlite3.connect('waste.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute('''CREATE TABLE IF NOT EXISTS users
        (id INTEGER PRIMARY KEY AUTOINCREMENT,
         name TEXT, email TEXT UNIQUE, password TEXT,
         role TEXT DEFAULT 'user', points INTEGER DEFAULT 0)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS complaints
        (id INTEGER PRIMARY KEY AUTOINCREMENT,
         user_id INTEGER, title TEXT, area TEXT,
         description TEXT, photo TEXT, status TEXT DEFAULT 'Pending',
         created_at TEXT)''')
    # Default Admin bana do
    try:
        conn.execute("INSERT INTO users (name,email,password,role) VALUES (?,?,?,?)",
            ('Admin','admin@gmail.com','admin123','admin'))
    except: pass
    conn.commit()
    conn.close()

init_db()

# --- HOME PAGE ---
@app.route('/')
def index():
    conn = get_db()
    total = conn.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
    pending = conn.execute("SELECT COUNT(*) FROM complaints WHERE status='Pending'").fetchone()[0]
    done = conn.execute("SELECT COUNT(*) FROM complaints WHERE status='Resolved'").fetchone()[0]
    complaints = conn.execute("SELECT * FROM complaints ORDER BY id DESC LIMIT 6").fetchall()
    conn.close()
    return render_template('index.html', total=total, pending=pending, done=done, complaints=complaints)

# --- REGISTER ---
@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        conn = get_db()
        try:
            conn.execute("INSERT INTO users (name,email,password) VALUES (?,?,?)", (name,email,password))
            conn.commit()
            flash("Register ho gaya! Ab login karo")
            return redirect(url_for('login'))
        except:
            flash("Ye email pehle se hai!")
        conn.close()
    return render_template('register.html')

# --- LOGIN ---
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email=? AND password=?", (email,password)).fetchone()
        conn.close()
        if user:
            session['user_id'] = user['id']
            session['name'] = user['name']
            session['role'] = user['role']
            if user['role'] == 'admin':
                return redirect(url_for('admin'))
            return redirect(url_for('dashboard'))
        else:
            flash("Galat email ya password!")
    return render_template('login.html')

# --- USER DASHBOARD ---
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session: return redirect(url_for('login'))
    conn = get_db()
    my = conn.execute("SELECT * FROM complaints WHERE user_id=? ORDER BY id DESC", (session['user_id'],)).fetchall()
    user = conn.execute("SELECT * FROM users WHERE id=?", (session['user_id'],)).fetchone()
    conn.close()
    return render_template('dashboard.html', complaints=my, user=user)

# --- NEW COMPLAINT ---
@app.route('/new_complaint', methods=['GET','POST'])
def new_complaint():
    if 'user_id' not in session: return redirect(url_for('login'))
    if request.method == 'POST':
        title = request.form['title']
        area = request.form['area']
        desc = request.form['description']
        photo = request.files['photo']
        filename = ""
        if photo and photo.filename != "":
            filename = secure_filename(photo.filename)
            photo.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        conn = get_db()
        conn.execute("INSERT INTO complaints (user_id,title,area,description,photo,created_at) VALUES (?,?,?,?,?,?)",
            (session['user_id'], title, area, desc, filename, datetime.now().strftime("%d-%m-%Y %H:%M")))
        conn.execute("UPDATE users SET points = points + 10 WHERE id=?", (session['user_id'],))
        conn.commit()
        conn.close()
        flash("Complaint daal di! +10 Points mile")
        return redirect(url_for('dashboard'))
    return render_template('new_complaint.html')

# --- ADMIN ---
@app.route('/admin')
def admin():
    if session.get('role') != 'admin': return redirect(url_for('login'))
    conn = get_db()
    complaints = conn.execute("SELECT complaints.*, users.name FROM complaints JOIN users ON complaints.user_id=users.id ORDER BY id DESC").fetchall()
    conn.close()
    return render_template('admin.html', complaints=complaints)

@app.route('/update_status/<int:id>/<status>')
def update_status(id, status):
    if session.get('role') != 'admin': return redirect(url_for('login'))
    conn = get_db()
    conn.execute("UPDATE complaints SET status=? WHERE id=?", (status, id))
    if status == 'Resolved':
        uid = conn.execute("SELECT user_id FROM complaints WHERE id=?", (id,)).fetchone()[0]
        conn.execute("UPDATE users SET points = points + 20 WHERE id=?", (uid,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)