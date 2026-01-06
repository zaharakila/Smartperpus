import os
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_from_directory
from db import query
from utils.auth import login_admin, logout_admin
from utils.decorators import admin_required
from config import UPLOAD_COVERS

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

# ------------- AUTH -------------
@admin_bp.get("/login")
def login():
    return render_template("admin/login.html")

@admin_bp.post("/login")
def login_post():
    username = request.form.get("username","").strip()
    password = request.form.get("password","").strip()
    # password TIDAK dihash sesuai permintaan (untuk testing mudah)
    rows = query("SELECT * FROM admins WHERE username=%s AND password=%s AND is_active=1 LIMIT 1", (username,password))
    if not rows:
        flash("Username atau password salah.", "danger")
        return redirect(url_for("admin.login"))
    login_admin(rows[0])
    flash("Berhasil login sebagai Admin.", "success")
    return redirect(url_for("admin.dashboard"))

@admin_bp.get("/logout")
def logout():
    logout_admin()
    flash("Anda telah logout.", "info")
    return redirect(url_for("admin.login"))

# ------------- DASHBOARD (harus match tampilan contoh) -------------
@admin_bp.get("/dashboard")
@admin_required
def dashboard():
    total_books = query("SELECT COUNT(*) c FROM books WHERE is_deleted=0")[0]['c']
    total_members = query("SELECT COUNT(*) c FROM members WHERE is_active=1")[0]['c']
    ongoing = query("SELECT COUNT(*) c FROM loans WHERE status IN ('approved','borrowed','lost_reported','lost_confirmed')")[0]['c']
    reports = query("SELECT COUNT(*) c FROM loans WHERE lost_flag=1")[0]['c']
    return render_template("admin/dashboard.html",
                           total_books=total_books,
                           total_members=total_members,
                           ongoing=ongoing,
                           reports=reports)

# ------------- CRUD BOOKS -------------
@admin_bp.get("/books")
@admin_required
def books_list():
    q = request.args.get("q","").strip()
    if q:
        rows = query("""SELECT * FROM books 
                        WHERE is_deleted=0 AND (title LIKE %s OR author LIKE %s OR category LIKE %s) 
                        ORDER BY created_at DESC""", (f"%{q}%", f"%{q}%", f"%{q}%"))
    else:
        rows = query("SELECT * FROM books WHERE is_deleted=0 ORDER BY created_at DESC")
    return render_template("admin/books_list.html", rows=rows, q=q)

@admin_bp.get("/books/create")
@admin_required
def books_create():
    return render_template("admin/books_form.html", row=None)

@admin_bp.post("/books/save")
@admin_required
def books_save():
    bid = request.form.get("id")
    title = request.form.get("title","").strip()
    author = request.form.get("author","").strip()
    category = request.form.get("category","").strip()
    description = request.form.get("description","").strip()
    stock_total = int(request.form.get("stock_total","0") or 0)
    stock_available = stock_total

    cover_path = None
    file = request.files.get("cover")
    if file and file.filename:
        os.makedirs(UPLOAD_COVERS, exist_ok=True)
        fname = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{file.filename}"
        save_path = os.path.join(UPLOAD_COVERS, fname)
        file.save(save_path)
        cover_path = f"uploads/covers/{fname}"

    if bid:
        # ambil stok available lama, sesuaikan jika total berubah
        old = query("SELECT * FROM books WHERE id=%s", (bid,))[0]
        if cover_path:
            query("""UPDATE books SET title=%s, author=%s, category=%s, description=%s, 
                     stock_total=%s, cover_path=%s WHERE id=%s""",
                  (title,author,category,description,stock_total,cover_path,bid))
        else:
            query("""UPDATE books SET title=%s, author=%s, category=%s, description=%s, 
                     stock_total=%s WHERE id=%s""",
                  (title,author,category,description,stock_total,bid))
        # hitung ulang available = available + (selisih total)
        diff = stock_total - old['stock_total']
        query("UPDATE books SET stock_available = GREATEST(0, stock_available + %s) WHERE id=%s", (diff, bid))
        flash("Buku berhasil diperbarui.", "success")
    else:
        query("""INSERT INTO books (title,author,category,description,cover_path,stock_total,stock_available)
                 VALUES (%s,%s,%s,%s,%s,%s,%s)""",
              (title,author,category,description,cover_path,stock_total,stock_available))
        flash("Buku baru ditambahkan.", "success")

    return redirect(url_for("admin.books_list"))

@admin_bp.get("/books/<int:bid>/edit")
@admin_required
def books_edit(bid):
    row = query("SELECT * FROM books WHERE id=%s AND is_deleted=0", (bid,))
    if not row:
        flash("Buku tidak ditemukan.", "warning")
        return redirect(url_for("admin.books_list"))
    return render_template("admin/books_form.html", row=row[0])

@admin_bp.post("/books/<int:bid>/delete")
@admin_required
def books_delete(bid):
    query("UPDATE books SET is_deleted=1 WHERE id=%s", (bid,))
    flash("Buku dihapus.", "info")
    return redirect(url_for("admin.books_list"))

# ------------- ADMIN USERS -------------
@admin_bp.get("/admins")
@admin_required
def admins_list():
    rows = query("SELECT id,username,is_active,created_at FROM admins ORDER BY created_at DESC")
    return render_template("admin/admins_list.html", rows=rows)

@admin_bp.post("/admins/add")
@admin_required
def admins_add():
    username = request.form.get("username","").strip()
    password = request.form.get("password","").strip()
    if not username or not password:
        flash("Username & Password wajib diisi.", "warning")
        return redirect(url_for("admin.admins_list"))
    exists = query("SELECT id FROM admins WHERE username=%s", (username,))
    if exists:
        flash("Username sudah ada.", "danger")
        return redirect(url_for("admin.admins_list"))
    query("INSERT INTO admins (username,password,is_active) VALUES (%s,%s,1)", (username,password))
    flash("Akun admin ditambahkan.", "success")
    return redirect(url_for("admin.admins_list"))

# ------------- MEMBERS (reset password) -------------
@admin_bp.get("/members")
@admin_required
def members_list():
    rows = query("SELECT id,name,email,is_active,created_at FROM members ORDER BY created_at DESC")
    return render_template("admin/members_list.html", rows=rows)

@admin_bp.post("/members/<int:mid>/reset")
@admin_required
def members_reset(mid):
    newpass = request.form.get("newpass","123456")
    query("UPDATE members SET password=%s WHERE id=%s", (newpass,mid))
    flash("Password member direset.", "success")
    return redirect(url_for("admin.members_list"))

# ------------- LOANS (konfirmasi pinjam, kembali, hilang, biaya) -------------
@admin_bp.get("/loans")
@admin_required
def loans_list():
    status = request.args.get("status","").strip()
    sql = """SELECT l.*, m.name as member_name, b.title as book_title
             FROM loans l 
             JOIN members m ON m.id=l.member_id
             JOIN books b ON b.id=l.book_id
             WHERE 1 """
    params = []
    if status:
        sql += " AND l.status=%s"
        params.append(status)
    sql += " ORDER BY l.created_at DESC"
    rows = query(sql, params)
    return render_template("admin/loans_list.html", rows=rows, status=status)

@admin_bp.get("/loans/<int:lid>")
@admin_required
def loan_detail(lid):
    rows = query("""SELECT l.*, m.name as member_name, m.email, b.title as book_title, b.cover_path
                    FROM loans l 
                    JOIN members m ON m.id=l.member_id
                    JOIN books b ON b.id=l.book_id
                    WHERE l.id=%s""", (lid,))
    if not rows:
        flash("Data tidak ditemukan.", "warning")
        return redirect(url_for("admin.loans_list"))
    return render_template("admin/loan_detail.html", row=rows[0])

@admin_bp.post("/loans/<int:lid>/approve")
@admin_required
def loan_approve(lid):
    # kurangi stok_available jika disetujui
    loan = query("SELECT * FROM loans WHERE id=%s", (lid,))[0]
    if loan['status'] not in ('requested',):
        flash("Status tidak valid untuk approve.", "warning")
        return redirect(url_for("admin.loan_detail", lid=lid))
    book = query("SELECT id,stock_available FROM books WHERE id=%s", (loan['book_id'],))[0]
    if book['stock_available'] <= 0:
        flash("Stok buku tidak mencukupi.", "danger")
        return redirect(url_for("admin.loan_detail", lid=lid))
    query("UPDATE books SET stock_available=stock_available-1 WHERE id=%s", (book['id'],))
    query("UPDATE loans SET status='approved', approved_at=NOW() WHERE id=%s", (lid,))
    flash("Peminjaman disetujui.", "success")
    return redirect(url_for("admin.loan_detail", lid=lid))

@admin_bp.post("/loans/<int:lid>/mark_borrowed")
@admin_required
def loan_mark_borrowed(lid):
    loan = query("SELECT * FROM loans WHERE id=%s", (lid,))[0]
    if loan['status'] != 'approved':
        flash("Hanya untuk status approved.", "warning")
        return redirect(url_for("admin.loan_detail", lid=lid))
    query("UPDATE loans SET status='borrowed', borrowed_at=NOW() WHERE id=%s", (lid,))
    flash("Status diubah ke borrowed.", "success")
    return redirect(url_for("admin.loan_detail", lid=lid))

@admin_bp.post("/loans/<int:lid>/confirm_return")
@admin_required
def loan_confirm_return(lid):
    loan = query("SELECT * FROM loans WHERE id=%s", (lid,))[0]
    if loan['status'] not in ('return_requested',):
        flash("Tidak ada permintaan pengembalian.", "warning")
        return redirect(url_for("admin.loan_detail", lid=lid))
    # kembalikan stok
    query("UPDATE books SET stock_available=stock_available+1 WHERE id=%s", (loan['book_id'],))
    query("UPDATE loans SET status='returned', return_confirmed_at=NOW(), return_date=NOW() WHERE id=%s", (lid,))
    flash("Pengembalian dikonfirmasi.", "success")
    return redirect(url_for("admin.loan_detail", lid=lid))

@admin_bp.post("/loans/<int:lid>/confirm_lost")
@admin_required
def loan_confirm_lost(lid):
    fee = float(request.form.get("lost_fee","0") or 0)
    notes = request.form.get("admin_notes","").strip()
    loan = query("SELECT * FROM loans WHERE id=%s", (lid,))[0]
    if loan['lost_flag'] != 1:
        flash("Member belum melaporkan kehilangan.", "warning")
        return redirect(url_for("admin.loan_detail", lid=lid))
    # konfirmasi kehilangan, tetapkan biaya
    query("""UPDATE loans SET status='lost_confirmed', lost_fee=%s, admin_notes=%s, lost_confirmed_at=NOW()
             WHERE id=%s""", (fee, notes, lid))
    flash("Kehilangan dikonfirmasi & biaya ditetapkan.", "success")
    return redirect(url_for("admin.loan_detail", lid=lid))

@admin_bp.post("/loans/<int:lid>/confirm_payment")
@admin_required
def loan_confirm_payment(lid):
    loan = query("SELECT * FROM loans WHERE id=%s", (lid,))[0]
    if loan['status'] not in ('lost_confirmed','lost_paid'):
        flash("Status tidak valid untuk konfirmasi pembayaran.", "warning")
        return redirect(url_for("admin.loan_detail", lid=lid))
    query("UPDATE loans SET status='lost_paid', payment_confirmed_at=NOW() WHERE id=%s", (lid,))
    flash("Pembayaran biaya kehilangan dikonfirmasi.", "success")
    return redirect(url_for("admin.loan_detail", lid=lid))

# ------------- Laporan Sirkulasi Sederhana -------------
@admin_bp.get("/reports")
@admin_required
def reports_list():
    rows = query("""SELECT l.*, m.name as member_name, b.title as book_title
                    FROM loans l 
                    JOIN members m ON m.id=l.member_id
                    JOIN books b ON b.id=l.book_id
                    ORDER BY l.created_at DESC LIMIT 200""")
    return render_template("admin/reports_list.html", rows=rows)
