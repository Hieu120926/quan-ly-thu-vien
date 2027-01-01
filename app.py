import os
from datetime import date, timedelta
from functools import wraps

import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-in-render-2027")

DATABASE_URL = os.environ.get("DATABASE_URL", "")
_db_ready = False


def get_conn():
    url = DATABASE_URL
    if not url:
        raise RuntimeError("Chưa cấu hình biến môi trường DATABASE_URL.")
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return psycopg2.connect(url, cursor_factory=RealDictCursor)


def init_db():
    global _db_ready
    if _db_ready or not DATABASE_URL:
        return
    conn = get_conn()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS admins (
                        id SERIAL PRIMARY KEY,
                        username VARCHAR(50) UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS sach (
                        id SERIAL PRIMARY KEY,
                        ma_sach VARCHAR(20) UNIQUE NOT NULL,
                        ten_sach VARCHAR(200) NOT NULL,
                        tac_gia VARCHAR(150) NOT NULL,
                        the_loai VARCHAR(100) NOT NULL,
                        so_luong INTEGER NOT NULL DEFAULT 1 CHECK (so_luong >= 0)
                    );
                    CREATE TABLE IF NOT EXISTS doc_gia (
                        id SERIAL PRIMARY KEY,
                        ma_dg VARCHAR(20) UNIQUE NOT NULL,
                        ho_ten VARCHAR(150) NOT NULL,
                        lop VARCHAR(50) NOT NULL,
                        sdt VARCHAR(20)
                    );
                    CREATE TABLE IF NOT EXISTS phieu_muon (
                        id SERIAL PRIMARY KEY,
                        id_sach INTEGER NOT NULL REFERENCES sach(id) ON DELETE RESTRICT,
                        id_doc_gia INTEGER NOT NULL REFERENCES doc_gia(id) ON DELETE RESTRICT,
                        ngay_muon DATE NOT NULL DEFAULT CURRENT_DATE,
                        han_tra DATE NOT NULL,
                        ngay_tra DATE,
                        trang_thai VARCHAR(30) NOT NULL DEFAULT 'Đang mượn'
                    );
                """)
                cur.execute("SELECT COUNT(*) AS c FROM admins")
                if cur.fetchone()["c"] == 0:
                    cur.execute(
                        "INSERT INTO admins (username, password_hash) VALUES (%s, %s)",
                        ("admin", generate_password_hash("admin123")),
                    )
        _db_ready = True
    finally:
        conn.close()


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


@app.before_request
def ensure_db():
    if request.endpoint not in ("health", "static") and DATABASE_URL:
        init_db()


@app.route("/health")
def health():
    return "ok", 200


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM admins WHERE username = %s", (username,))
                user = cur.fetchone()
        finally:
            conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user"] = user["username"]
            return redirect(url_for("index"))
        flash("Sai tài khoản hoặc mật khẩu.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def index():
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS dau_sach, COALESCE(SUM(so_luong), 0) AS tong_ban FROM sach")
            sach_stat = cur.fetchone()
            cur.execute("SELECT COUNT(*) AS tong_dg FROM doc_gia")
            dg_stat = cur.fetchone()
            cur.execute("SELECT COUNT(*) AS dang_muon FROM phieu_muon WHERE trang_thai = 'Đang mượn'")
            muon_stat = cur.fetchone()
            cur.execute(
                "SELECT COUNT(*) AS qua_han FROM phieu_muon WHERE trang_thai = 'Đang mượn' AND han_tra < CURRENT_DATE"
            )
            quahan_stat = cur.fetchone()
            cur.execute("""
                SELECT pm.*, s.ma_sach, s.ten_sach, d.ma_dg, d.ho_ten
                FROM phieu_muon pm
                JOIN sach s ON s.id = pm.id_sach
                JOIN doc_gia d ON d.id = pm.id_doc_gia
                ORDER BY pm.id DESC
                LIMIT 8
            """)
            recent = cur.fetchall()
    finally:
        conn.close()
    return render_template(
        "index.html",
        sach_stat=sach_stat,
        dg_stat=dg_stat,
        muon_stat=muon_stat,
        quahan_stat=quahan_stat,
        recent=recent,
        today=date.today(),
    )


@app.route("/sach", methods=["GET", "POST"])
@login_required
def sach():
    conn = get_conn()
    try:
        if request.method == "POST":
            action = request.form.get("action")
            try:
                with conn:
                    with conn.cursor() as cur:
                        if action == "add":
                            cur.execute(
                                "INSERT INTO sach (ma_sach, ten_sach, tac_gia, the_loai, so_luong) VALUES (%s, %s, %s, %s, %s)",
                                (
                                    request.form["ma_sach"].strip(),
                                    request.form["ten_sach"].strip(),
                                    request.form["tac_gia"].strip(),
                                    request.form["the_loai"].strip(),
                                    int(request.form["so_luong"]),
                                ),
                            )
                            flash("Đã thêm sách mới.", "success")
                        elif action == "edit":
                            cur.execute(
                                "UPDATE sach SET ma_sach=%s, ten_sach=%s, tac_gia=%s, the_loai=%s, so_luong=%s WHERE id=%s",
                                (
                                    request.form["ma_sach"].strip(),
                                    request.form["ten_sach"].strip(),
                                    request.form["tac_gia"].strip(),
                                    request.form["the_loai"].strip(),
                                    int(request.form["so_luong"]),
                                    int(request.form["id"]),
                                ),
                            )
                            flash("Đã cập nhật thông tin sách.", "success")
                        elif action == "delete":
                            cur.execute("DELETE FROM sach WHERE id=%s", (int(request.form["id"]),))
                            flash("Đã xóa sách.", "success")
            except psycopg2.IntegrityError:
                flash("Không thể thực hiện (trùng mã sách hoặc sách đang có phiếu mượn).", "danger")
            return redirect(url_for("sach"))

        q = request.args.get("q", "").strip()
        with conn.cursor() as cur:
            if q:
                like = f"%{q}%"
                cur.execute(
                    "SELECT * FROM sach WHERE ma_sach ILIKE %s OR ten_sach ILIKE %s OR tac_gia ILIKE %s OR the_loai ILIKE %s ORDER BY id DESC",
                    (like, like, like, like),
                )
            else:
                cur.execute("SELECT * FROM sach ORDER BY id DESC")
            ds = cur.fetchall()
    finally:
        conn.close()
    return render_template("sach.html", ds=ds, q=q)


@app.route("/doc-gia", methods=["GET", "POST"])
@login_required
def doc_gia():
    conn = get_conn()
    try:
        if request.method == "POST":
            action = request.form.get("action")
            try:
                with conn:
                    with conn.cursor() as cur:
                        if action == "add":
                            cur.execute(
                                "INSERT INTO doc_gia (ma_dg, ho_ten, lop, sdt) VALUES (%s, %s, %s, %s)",
                                (
                                    request.form["ma_dg"].strip(),
                                    request.form["ho_ten"].strip(),
                                    request.form["lop"].strip(),
                                    request.form.get("sdt", "").strip(),
                                ),
                            )
                            flash("Đã thêm độc giả mới.", "success")
                        elif action == "edit":
                            cur.execute(
                                "UPDATE doc_gia SET ma_dg=%s, ho_ten=%s, lop=%s, sdt=%s WHERE id=%s",
                                (
                                    request.form["ma_dg"].strip(),
                                    request.form["ho_ten"].strip(),
                                    request.form["lop"].strip(),
                                    request.form.get("sdt", "").strip(),
                                    int(request.form["id"]),
                                ),
                            )
                            flash("Đã cập nhật độc giả.", "success")
                        elif action == "delete":
                            cur.execute("DELETE FROM doc_gia WHERE id=%s", (int(request.form["id"]),))
                            flash("Đã xóa độc giả.", "success")
            except psycopg2.IntegrityError:
                flash("Không thể thực hiện (trùng mã độc giả hoặc độc giả đang có phiếu mượn).", "danger")
            return redirect(url_for("doc_gia"))

        q = request.args.get("q", "").strip()
        with conn.cursor() as cur:
            if q:
                like = f"%{q}%"
                cur.execute(
                    "SELECT * FROM doc_gia WHERE ma_dg ILIKE %s OR ho_ten ILIKE %s OR lop ILIKE %s OR sdt ILIKE %s ORDER BY id DESC",
                    (like, like, like, like),
                )
            else:
                cur.execute("SELECT * FROM doc_gia ORDER BY id DESC")
            ds = cur.fetchall()
    finally:
        conn.close()
    return render_template("doc_gia.html", ds=ds, q=q)


@app.route("/muon-tra", methods=["GET", "POST"])
@login_required
def muon_tra():
    conn = get_conn()
    try:
        if request.method == "POST":
            action = request.form.get("action")
            with conn:
                with conn.cursor() as cur:
                    if action == "borrow":
                        id_sach = int(request.form["id_sach"])
                        id_dg = int(request.form["id_doc_gia"])
                        han_tra = request.form["han_tra"]
                        cur.execute("SELECT so_luong FROM sach WHERE id=%s FOR UPDATE", (id_sach,))
                        row = cur.fetchone()
                        if not row or row["so_luong"] <= 0:
                            flash("Sách này đã hết số lượng để cho mượn.", "danger")
                        else:
                            cur.execute(
                                "INSERT INTO phieu_muon (id_sach, id_doc_gia, ngay_muon, han_tra, trang_thai) VALUES (%s, %s, CURRENT_DATE, %s, 'Đang mượn')",
                                (id_sach, id_dg, han_tra),
                            )
                            cur.execute("UPDATE sach SET so_luong = so_luong - 1 WHERE id=%s", (id_sach,))
                            flash("Đã lập phiếu mượn thành công.", "success")
                    elif action == "return":
                        pm_id = int(request.form["id"])
                        cur.execute(
                            "UPDATE phieu_muon SET trang_thai='Đã trả', ngay_tra=CURRENT_DATE WHERE id=%s AND trang_thai='Đang mượn' RETURNING id_sach",
                            (pm_id,),
                        )
                        updated = cur.fetchone()
                        if updated:
                            cur.execute("UPDATE sach SET so_luong = so_luong + 1 WHERE id=%s", (updated["id_sach"],))
                            flash("Đã xác nhận trả sách.", "success")
            return redirect(url_for("muon_tra"))

        status = request.args.get("status", "")
        with conn.cursor() as cur:
            cur.execute("SELECT id, ma_sach, ten_sach, so_luong FROM sach ORDER BY ten_sach")
            ds_sach = cur.fetchall()
            cur.execute("SELECT id, ma_dg, ho_ten, lop FROM doc_gia ORDER BY ho_ten")
            ds_dg = cur.fetchall()
            if status in ("Đang mượn", "Đã trả"):
                cur.execute("""
                    SELECT pm.*, s.ma_sach, s.ten_sach, d.ma_dg, d.ho_ten
                    FROM phieu_muon pm
                    JOIN sach s ON s.id = pm.id_sach
                    JOIN doc_gia d ON d.id = pm.id_doc_gia
                    WHERE pm.trang_thai = %s
                    ORDER BY pm.id DESC
                """, (status,))
            else:
                cur.execute("""
                    SELECT pm.*, s.ma_sach, s.ten_sach, d.ma_dg, d.ho_ten
                    FROM phieu_muon pm
                    JOIN sach s ON s.id = pm.id_sach
                    JOIN doc_gia d ON d.id = pm.id_doc_gia
                    ORDER BY pm.id DESC
                """)
            ds_pm = cur.fetchall()
    finally:
        conn.close()
    default_due = (date.today() + timedelta(days=14)).isoformat()
    return render_template(
        "muon_tra.html",
        ds_pm=ds_pm,
        ds_sach=ds_sach,
        ds_dg=ds_dg,
        status=status,
        today=date.today(),
        default_due=default_due,
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
