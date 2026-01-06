from functools import wraps
from flask import redirect, url_for, flash
from utils.auth import is_admin_logged_in, is_member_logged_in

def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not is_admin_logged_in():
            flash("Silakan login sebagai Admin.", "danger")
            return redirect(url_for("admin.login"))
        return f(*args, **kwargs)
    return wrapper

def member_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not is_member_logged_in():
            flash("Silakan login sebagai Member.", "danger")
            return redirect(url_for("member.login"))
        return f(*args, **kwargs)
    return wrapper
