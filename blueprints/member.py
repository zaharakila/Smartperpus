import os
from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash
from db import query
from utils.auth import login_member, logout_member
from utils.decorators import member_required
from utils.search import elicitation_search, did_you_mean
from config import UPLOAD_PAYMENTS

member_bp = Blueprint("member", __name__, url_prefix="/member")

# ---------- AUTH ----------
@member_bp.get("/login")
def login():
    return render_template("member/landing.html")

@member_bp.post("/login")
def login_post():
    email = request.form.get("email","").strip().lower()
    password = request.form.get("password","").strip()
    rows = query("SELECT * FROM members WHERE email=%s AND password=%s AND is_active=1 LIMIT 1", (email,password))
    if not rows:
        flash("Email atau password salah.", "danger")
        return redirect(url_for("member.login"))
    login_member(rows[0])
    flash("Berhasil login.", "success")
    return redirect(url_for("member.dashboard"))

@member_bp.get("/register")
def register():
    return render_template("member/register.html")

@member_bp.post("/register")
def register_post():
    name = request.form.get("name","").strip()
    email = request.form.get("email","").strip().lower()
    password = request.form.get("password","").strip()
    if not all([name,email,password]):
        flash("Lengkapi semua kolom.", "warning")
        return redirect(url_for("member.register"))
    exists = query("SELECT id FROM members WHERE email=%s", (email,))
    if exists:
        flash("Email sudah terdaftar.", "danger")
        return redirect(url_for("member.register"))
    query("INSERT INTO members (name,email,password,is_active) VALUES (%s,%s,%s,1)", (name,email,password))
    flash("Registrasi berhasil, silakan login.", "success")
    return redirect(url_for("member.login"))

@member_bp.get("/logout")
def logout():
    logout_member()
    flash("Anda telah logout.", "info")
    return redirect(url_for("member.login"))

# ---------- DASHBOARD (sama seperti contoh tampilan) ----------
@member_bp.get("/dashboard")
@member_required
def dashboard():
    total_books = query("SELECT COUNT(*) c FROM books WHERE is_deleted=0")[0]['c']
    # untuk kartu 'Anggota' pakai total members aktif
    total_members = query("SELECT COUNT(*) c FROM members WHERE is_active=1")[0]['c']
    ongoing = query("SELECT COUNT(*) c FROM loans WHERE member_id=%s AND status IN ('approved','borrowed','lost_reported','lost_confirmed')",
                    (int(request.cookies.get('_dummy', '0') or 0),))  # dummy agar query param sesuai, tidak dipakai
    # ongoing sebenarnya untuk semua member? Di dashboard member, tampilkan ongoing milik user:
    from utils.auth import is_member_logged_in
    my_id = None
    if is_member_logged_in():
        from flask import session
        my_id = session['member_id']
        C = query("SELECT COUNT(*) c FROM loans WHERE member_id=%s AND status IN ('approved','borrowed','lost_reported','lost_confirmed')", (my_id,))
        ongoing = [ {'c': C[0]['c']} ]
    else:
        ongoing = [ {'c': 0} ]
    my_reports = query("SELECT COUNT(*) c FROM loans WHERE member_id=%s AND lost_flag=1", (my_id,))[0]['c']
    return render_template("member/dashboard.html",
                           total_books=total_books,
                           total_members=total_members,
                           ongoing=ongoing[0]['c'],
                           reports=my_reports)

# ---------- BROWSE & SMART SEARCH (ELICITATION) ----------
@member_bp.get("/books")
@member_required
def books_browse():
    q = request.args.get("q","")
    suggestion = ""
    rows = []
    if q:
        rows = elicitation_search(q, limit=60)
        suggestion = did_you_mean(q)
    else:
        rows = query("SELECT * FROM books WHERE is_deleted=0 ORDER BY created_at DESC LIMIT 60")
    return render_template("member/books_browse.html", rows=rows, q=q, suggestion=suggestion)

# ---------- AJUKAN PINJAM ----------
@member_bp.post("/books/<int:bid>/request")
@member_required
def request_loan(bid):
    from flask import session
    member_id = session['member_id']
    # cek stok
    bk = query("SELECT id,stock_available FROM books WHERE id=%s AND is_deleted=0", (bid,))
    if not bk:
        flash("Buku tidak ditemukan.", "warning")
        return redirect(url_for("member.books_browse"))
    if bk[0]['stock_available'] <= 0:
        flash("Maaf, stok buku sedang kosong.", "danger")
        return redirect(url_for("member.books_browse"))
    # buat request
    due = datetime.now() + timedelta(days=7)
    query("""INSERT INTO loans (member_id,book_id,status,due_date) 
             VALUES (%s,%s,'requested',%s)""", (member_id,bid,due.strftime("%Y-%m-%d %H:%M:%S")))
    flash("Permintaan peminjaman dikirim. Menunggu konfirmasi Admin.", "success")
    return redirect(url_for("member.my_loans"))

# ---------- LIST PINJAMAN SAYA ----------
@member_bp.get("/loans")
@member_required
def my_loans():
    from flask import session
    member_id = session['member_id']
    rows = query("""SELECT l.*, b.title, b.cover_path 
                    FROM loans l JOIN books b ON b.id=l.book_id 
                    WHERE l.member_id=%s ORDER BY l.created_at DESC""", (member_id,))
    return render_template("member/my_loans.html", rows=rows)

@member_bp.get("/loans/<int:lid>")
@member_required
def loan_detail(lid):
    from flask import session
    member_id = session['member_id']
    rows = query("""SELECT l.*, b.title, b.cover_path
                    FROM loans l JOIN books b ON b.id=l.book_id WHERE l.id=%s AND l.member_id=%s""", (lid,member_id))
    if not rows:
        flash("Data tidak ditemukan.", "warning")
        return redirect(url_for("member.my_loans"))
    return render_template("member/loan_detail.html", row=rows[0])

@member_bp.get("/")
def landing_member():
    return render_template("member/landing.html")


# ---------- KEMBALIKAN BUKU / LAPOR HILANG ----------
@member_bp.post("/loans/<int:lid>/return")
@member_required
def return_request(lid):
    row = query("SELECT * FROM loans WHERE id=%s", (lid,))
    if not row or row[0]['status'] not in ('borrowed','approved'):
        flash("Tidak bisa mengajukan pengembalian untuk status ini.", "warning")
        return redirect(url_for("member.loan_detail", lid=lid))
    query("UPDATE loans SET status='return_requested', return_requested_at=NOW() WHERE id=%s", (lid,))
    flash("Permintaan pengembalian terkirim. Menunggu konfirmasi Admin.", "success")
    return redirect(url_for("member.loan_detail", lid=lid))

@member_bp.post("/loans/<int:lid>/report_lost")
@member_required
def report_lost(lid):
    lost = request.form.get("lost_choice","tidak")
    desc = request.form.get("lost_desc","").strip()
    if lost != "iya":
        flash("Tandai 'Buku hilang?' = iya untuk laporan kehilangan.", "warning")
        return redirect(url_for("member.loan_detail", lid=lid))
    if not desc:
        flash("Deskripsi kehilangan wajib diisi.", "warning")
        return redirect(url_for("member.loan_detail", lid=lid))
    query("""UPDATE loans SET lost_flag=1, lost_desc=%s, status='lost_reported', lost_reported_at=NOW()
             WHERE id=%s""", (desc, lid))
    flash("Laporan kehilangan dikirim. Menunggu konfirmasi & biaya dari Admin.", "info")
    return redirect(url_for("member.loan_detail", lid=lid))

# ---------- UPLOAD BUKTI TRANSFER ----------
@member_bp.post("/loans/<int:lid>/upload_payment")
@member_required
def upload_payment(lid):
    file = request.files.get("payment_proof")
    if not file or not file.filename:
        flash("File bukti transfer belum dipilih.", "warning")
        return redirect(url_for("member.loan_detail", lid=lid))
    os.makedirs(UPLOAD_PAYMENTS, exist_ok=True)
    fname = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{file.filename}"
    save_path = os.path.join(UPLOAD_PAYMENTS, fname)
    file.save(save_path)
    rel = f"uploads/payments/{fname}"
    query("UPDATE loans SET payment_proof_path=%s, status='lost_paid' WHERE id=%s", (rel, lid))
    flash("Bukti transfer diunggah. Menunggu konfirmasi Admin.", "success")
    return redirect(url_for("member.loan_detail", lid=lid))
