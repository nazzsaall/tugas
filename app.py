from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from config import db, fernet, SECRET_KEY
from firebase_config import firebaseConfig
import pyrebase
import uuid
from datetime import datetime
import os

# ==================================
# 🔹 Inisialisasi Flask App
# ==================================
app = Flask(__name__)
app.secret_key = SECRET_KEY

# Folder sementara untuk upload file
UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# ==================================
# 🔹 Inisialisasi Login Manager
# ==================================
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# ==================================
# 🔹 Firebase Setup
# ==================================
firebase = pyrebase.initialize_app(firebaseConfig)
auth = firebase.auth()
storage = firebase.storage()  # untuk upload file ke Firebase Storage


# ==================================
# 🔹 Model User (Flask-Login)
# ==================================
class User(UserMixin):
    def __init__(self, uid, username, email):
        self.id = uid
        self.username = username
        self.email = email


@login_manager.user_loader
def load_user(user_id):
    user_doc = db.collection("users").document(user_id).get()
    if user_doc.exists:
        data = user_doc.to_dict()
        return User(uid=user_id, username=data.get("username"), email=data.get("email"))
    return None


# ==================================
# 🔹 ROUTES
# ==================================

@app.route('/')
def home():
    return redirect(url_for('login'))


# ========== REGISTER ==========
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()

        if not username or not email or not password:
            flash('⚠️ Semua kolom wajib diisi.', 'warning')
            return render_template('register.html')

        try:
            # Cek apakah username sudah digunakan
            if db.collection("users").where("username", "==", username).get():
                flash('❌ Username sudah digunakan!', 'danger')
                return render_template('register.html')

            # Cek apakah email sudah digunakan
            if db.collection("users").where("email", "==", email).get():
                flash('❌ Email sudah digunakan!', 'danger')
                return render_template('register.html')

            # Buat akun di Firebase Authentication
            user = auth.create_user_with_email_and_password(email, password)
            uid = user['localId']

            # Simpan data user di Firestore
            db.collection("users").document(uid).set({
                "username": username,
                "email": email,
                "uid": uid
            })

            flash('✅ Akun berhasil dibuat! Silakan login.', 'success')
            return redirect(url_for('login'))

        except Exception as e:
            error_message = str(e)
            if "EMAIL_EXISTS" in error_message:
                flash("❌ Email sudah terdaftar di sistem.", "danger")
            elif "INVALID_EMAIL" in error_message:
                flash("❌ Format email tidak valid.", "danger")
            elif "WEAK_PASSWORD" in error_message:
                flash("❌ Password terlalu lemah. Gunakan minimal 6 karakter.", "danger")
            else:
                flash(f"❌ Gagal register: {error_message}", "danger")

    return render_template('register.html')


# ========== LOGIN ==========
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        try:
            user = auth.sign_in_with_email_and_password(email, password)
            user_info = auth.get_account_info(user['idToken'])['users'][0]
            uid = user_info['localId']

            user_doc = db.collection("users").document(uid).get()
            if not user_doc.exists:
                flash('⚠️ Akun tidak ditemukan di Firestore.', 'danger')
                return render_template('login.html')

            data = user_doc.to_dict()
            user_obj = User(uid=uid, username=data.get("username"), email=email)
            login_user(user_obj)

            flash('✅ Login berhasil!', 'success')
            return redirect(url_for('dashboard'))

        except Exception as e:
            flash(f'❌ Gagal login: {str(e)}', 'danger')

    return render_template('login.html')


# ========== LOGOUT ==========
@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Anda telah logout.', 'info')
    return redirect(url_for('login'))


# ========== DASHBOARD ==========
@app.route('/dashboard')
@login_required
def dashboard():
    notes_ref = db.collection("notes").where("user_id", "==", current_user.id).get()
    notes = [dict(id=n.id, **n.to_dict()) for n in notes_ref]
    
    # Urutkan berdasarkan tanggal terbaru
    notes.sort(key=lambda x: x.get('created_at', ''), reverse=True)
    return render_template('dashboard.html', notes=notes, user=current_user)


# ========== LIHAT CATATAN ==========
@app.route('/note/<note_id>')
@login_required
def view_note(note_id):
    note_doc = db.collection("notes").document(note_id).get()
    if not note_doc.exists:
        flash('Catatan tidak ditemukan.', 'danger')
        return redirect(url_for('dashboard'))

    note = note_doc.to_dict()
    decrypted_content = fernet.decrypt(note['content'].encode()).decode()
    return render_template('note.html', note=note, content=decrypted_content)


# ========== TAMBAH CATATAN + UPLOAD FILE ==========
@app.route('/add_note', methods=['GET', 'POST'])
@login_required
def add_note():
    if request.method == 'POST':
        title = request.form['title']
        content = request.form['content']
        file = request.files.get('file')  # file upload opsional

        encrypted_content = fernet.encrypt(content.encode()).decode()
        note_id = str(uuid.uuid4())

        # Simpan file ke Firebase Storage (jika ada)
        file_url = None
        if file and file.filename != '':
            local_path = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
            file.save(local_path)
            storage.child(f"uploads/{current_user.id}/{file.filename}").put(local_path)
            file_url = storage.child(f"uploads/{current_user.id}/{file.filename}").get_url(None)
            os.remove(local_path)  # hapus file lokal setelah upload

        # Simpan catatan ke Firestore
        db.collection("notes").document(note_id).set({
            "user_id": current_user.id,
            "title": title,
            "content": encrypted_content,
            "file_url": file_url,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })

        flash('✅ Catatan berhasil ditambahkan!', 'success')
        return redirect(url_for('dashboard'))

    return render_template('add_note.html')


# ==================================
# 🔹 Jalankan Aplikasi
# ==================================
if __name__ == '__main__':
    app.run(debug=True)
