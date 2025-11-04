import os
from cryptography.fernet import Fernet
import firebase_admin
from firebase_admin import credentials, firestore, auth

# ==========================
# 🔐 Flask Secret Key
# ==========================
SECRET_KEY = os.environ.get('SECRET_KEY', 'kunci-rahasia-flask-anda')

# ==========================
# 🔒 Encryption Key
# ==========================
ENCRYPTION_KEY = os.environ.get(
    'ENCRYPTION_KEY',
    'S7IUyZKRt7TnSmn7wZZ8Bs3Yx8BcdK1Oa1g8Fkthh7c='
)
fernet = Fernet(ENCRYPTION_KEY)

# ==========================
# 🔥 Firebase Setup
# ==========================
FIREBASE_CRED_PATH = os.path.join(
    os.path.dirname(__file__),
    "wawa-d51df-firebase-adminsdk-fbsvc-d9df4fde35.json"
)

if not firebase_admin._apps:
    cred = credentials.Certificate(FIREBASE_CRED_PATH)
    firebase_admin.initialize_app(cred)

db = firestore.client()
firebase_auth = auth

# ==========================
# 📁 Folder Upload
# ==========================
UPLOAD_FOLDER = os.path.join(os.getcwd(), 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

print("✅ Firebase connected successfully!")
