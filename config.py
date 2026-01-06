import os

# ======= Ubah kredensial DB di sini =======
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_USER = os.getenv("DB_USER", "root")
DB_PASS = os.getenv("DB_PASS", "")
DB_NAME = os.getenv("DB_NAME", "smart_perpus")
DB_PORT = int(os.getenv("DB_PORT", "3306"))

# Folder upload
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_COVERS = os.path.join(BASE_DIR, "static", "uploads", "covers")
UPLOAD_PAYMENTS = os.path.join(BASE_DIR, "static", "uploads", "payments")

# Secret Key
SECRET_KEY = os.getenv("SECRET_KEY", "dev-smart-perpus")
