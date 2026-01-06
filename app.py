import os
from flask import Flask, redirect, url_for
from config import SECRET_KEY, UPLOAD_COVERS, UPLOAD_PAYMENTS
from blueprints.admin import admin_bp
from blueprints.member import member_bp

def create_app():
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.secret_key = SECRET_KEY

    # register blueprints
    app.register_blueprint(admin_bp)
    app.register_blueprint(member_bp)

    # pastikan folder upload ada
    os.makedirs(UPLOAD_COVERS, exist_ok=True)
    os.makedirs(UPLOAD_PAYMENTS, exist_ok=True)

    @app.get("/")
    def index():
        return redirect(url_for("member.login"))

    return app

if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)
