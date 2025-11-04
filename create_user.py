from app import app, db
from models import User

with app.app_context():
    db.create_all()
    # Buat akun contoh (ganti username/password)
    user = User(username='admin')
    user.set_password('admin')
    db.session.add(user)
    db.session.commit()
    print("Akun dibuat! Username: admin, Password: password123")