import os
from datetime import date, datetime, timedelta
from functools import wraps
import random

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
                    CREATE TABLE IF NOT EXISTS plans (
                        id SERIAL PRIMARY KEY,
                        ma_goi VARCHAR(20) UNIQUE NOT NULL,
                        ten_goi VARCHAR(50) NOT NULL,
                        gia_thang INTEGER NOT NULL DEFAULT 0,
                        max_sach INTEGER,
                        max_doc_gia INTEGER,
                        max_tai_khoan INTEGER,
                        mo_ta TEXT
                    );
                    CREATE TABLE IF NOT EXISTS libraries (
                        id SERIAL PRIMARY KEY,
                        ma_tv VARCHAR(20) UNIQUE NOT NULL,
                        ten_thu_vien VARCHAR(200) NOT NULL,
                        id_plan INTEGER NOT NULL REFERENCES plans(id) ON DELETE RESTRICT,
                        ngay_het_han DATE,
                        trang_thai VARCHAR(30) NOT NULL DEFAULT 'Hoạt động'
                    );
                    CREATE TABLE IF NOT EXISTS lich_su_thanh_toan (
                        id SERIAL PRIMARY KEY,
                        id_library INTEGER NOT NULL REFERENCES libraries(id) ON DELETE CASCADE,
                        id_plan INTEGER NOT NULL REFERENCES plans(id) ON DELETE RESTRICT,
                        phuong_thuc VARCHAR(30) NOT NULL,
                        so_tien INTEGER NOT NULL DEFAULT 0,
                        ma_giao_dich VARCHAR(50) UNIQUE NOT NULL,
                        trang_thai VARCHAR(30) NOT NULL DEFAULT 'Thành công',
                        ngay_tao TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );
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
                cur.execute("""
                    INSERT INTO plans (ma_goi, ten_goi, gia_thang, max_sach, max_doc_gia, max_tai_khoan, mo_ta) VALUES
                    ('free', 'Free', 0, 10, 10, 1, 'Phù hợp thư viện nhỏ, dùng thử miễn phí các nghiệp vụ cơ bản.'),
                    ('standard', 'Standard', 99000, 100, 100, 5, 'Phù hợp trường học vừa, mở rộng giới hạn sách, độc giả và thủ thư.'),
                    ('pro', 'Pro', 249000, NULL, NULL, NULL, 'Không giới hạn quy mô dữ liệu và tài khoản, hỗ trợ ưu tiên 24/7.')
                    ON CONFLICT (ma_goi) DO NOTHING;
                """)
                cur.execute("""
                    INSERT INTO libraries (ma_tv, ten_thu_vien, id_plan, ngay_het_han, trang_thai)
                    SELECT 'TV001', 'Thư viện Đại học Hàng hải Việt Nam', p.id, NULL, 'Hoạt động'
                    FROM plans p
                    WHERE p.ma_goi = 'free'
                      AND NOT EXISTS (SELECT 1 FROM libraries WHERE ma_tv = 'TV001');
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


def get_current_library(cur):
    cur.execute("""
        SELECT l.*, p.ma_goi, p.ten_goi, p.gia_thang,
               p.max_sach, p.max_doc_gia, p.max_tai_khoan, p.mo_ta
        FROM libraries l
        JOIN plans p ON p.id = l.id_plan
        WHERE l.ma_tv = 'TV001'
        LIMIT 1
    """)
    return cur.fetchone()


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
            library = get_current_library(cur)
    finally:
        conn.close()
    return render_template(
        "index.html",
        sach_stat=sach_stat,
        dg_stat=dg_stat,
        muon_stat=muon_stat,
        quahan_stat=quahan_stat,
        recent=recent,
        library=library,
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
                            lib = get_current_library(cur)
                            cur.execute("SELECT COUNT(*) AS c FROM sach")
                            cnt_sach = cur.fetchone()["c"]
                            if lib and lib["max_sach"] is not None and cnt_sach >= lib["max_sach"]:
                                flash(
                                    f"Gói {lib['ten_goi']} chỉ cho phép tối đa {lib['max_sach']} đầu sách. Vui lòng nâng cấp gói tại mục Gói dịch vụ.",
                                    "warning",
                                )
                                return redirect(url_for("sach"))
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
                            lib = get_current_library(cur)
                            cur.execute("SELECT COUNT(*) AS c FROM doc_gia")
                            cnt_dg = cur.fetchone()["c"]
                            if lib and lib["max_doc_gia"] is not None and cnt_dg >= lib["max_doc_gia"]:
                                flash(
                                    f"Gói {lib['ten_goi']} chỉ cho phép tối đa {lib['max_doc_gia']} độc giả. Vui lòng nâng cấp gói tại mục Gói dịch vụ.",
                                    "warning",
                                )
                                return redirect(url_for("doc_gia"))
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


@app.route("/goi-dich-vu", methods=["GET", "POST"])
@login_required
def goi_dich_vu():
    conn = get_conn()
    try:
        if request.method == "POST":
            ma_goi = request.form.get("ma_goi", "").strip()
            phuong_thuc = request.form.get("phuong_thuc", "VNPay").strip()
            if phuong_thuc not in ("VNPay", "MoMo"):
                phuong_thuc = "VNPay"
            with conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT * FROM plans WHERE ma_goi = %s", (ma_goi,))
                    plan = cur.fetchone()
                    lib = get_current_library(cur)
                    if not plan or not lib:
                        flash("Không tìm thấy gói dịch vụ phù hợp.", "danger")
                        return redirect(url_for("goi_dich_vu"))

                    prefix = "VNP" if phuong_thuc == "VNPay" else "MOMO"
                    ma_gd = f"{prefix}{datetime.now().strftime('%Y%m%d%H%M%S')}{random.randint(10, 99)}"
                    han_moi = None if plan["gia_thang"] == 0 else (date.today() + timedelta(days=30))

                    cur.execute(
                        "UPDATE libraries SET id_plan = %s, ngay_het_han = %s WHERE id = %s",
                        (plan["id"], han_moi, lib["id"]),
                    )
                    if plan["gia_thang"] > 0:
                        cur.execute(
                            """
                            INSERT INTO lich_su_thanh_toan (id_library, id_plan, phuong_thuc, so_tien, ma_giao_dich, trang_thai)
                            VALUES (%s, %s, %s, %s, %s, 'Thành công (Sandbox)')
                            """,
                            (lib["id"], plan["id"], phuong_thuc, plan["gia_thang"], ma_gd),
                        )
                        flash(
                            f"Đã nâng cấp lên gói {plan['ten_goi']} qua {phuong_thuc} (mã GD: {ma_gd}).",
                            "success",
                        )
                    else:
                        flash("Đã chuyển về gói Free.", "info")
            return redirect(url_for("goi_dich_vu"))

        with conn.cursor() as cur:
            library = get_current_library(cur)
            cur.execute("SELECT * FROM plans ORDER BY gia_thang ASC")
            plans = cur.fetchall()
            cur.execute("SELECT COUNT(*) AS c FROM sach")
            cnt_sach = cur.fetchone()["c"]
            cur.execute("SELECT COUNT(*) AS c FROM doc_gia")
            cnt_dg = cur.fetchone()["c"]
            cur.execute("SELECT COUNT(*) AS c FROM admins")
            cnt_admin = cur.fetchone()["c"]
            cur.execute("""
                SELECT t.*, p.ten_goi
                FROM lich_su_thanh_toan t
                JOIN plans p ON p.id = t.id_plan
                ORDER BY t.id DESC
                LIMIT 10
            """)
            history = cur.fetchall()
    finally:
        conn.close()
    return render_template(
        "goi_dich_vu.html",
        library=library,
        plans=plans,
        cnt_sach=cnt_sach,
        cnt_dg=cnt_dg,
        cnt_admin=cnt_admin,
        history=history,
    )




@app.route("/register", methods=["GET", "POST"])
def register():
    if "user" in session:
        return redirect(url_for("index"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if len(username) < 3:
            flash("Tên tài khoản phải có ít nhất 3 ký tự.", "danger")
            return redirect(url_for("register"))
        if len(password) < 4:
            flash("Mật khẩu phải có ít nhất 4 ký tự.", "danger")
            return redirect(url_for("register"))
        if password != confirm:
            flash("Mật khẩu xác nhận không khớp.", "danger")
            return redirect(url_for("register"))
        conn = get_conn()
        try:
            with conn:
                with conn.cursor() as cur:
                    lib = get_current_library(cur)
                    cur.execute("SELECT COUNT(*) AS c FROM admins")
                    cnt_admin = cur.fetchone()["c"]
                    if lib and lib["max_tai_khoan"] is not None and cnt_admin >= lib["max_tai_khoan"]:
                        flash(
                            f"Gói {lib['ten_goi']} chỉ cho phép tối đa {lib['max_tai_khoan']} tài khoản thủ thư. Vui lòng đăng nhập tài khoản quản trị để nâng cấp gói.",
                            "warning",
                        )
                        return redirect(url_for("register"))
                    cur.execute(
                        "INSERT INTO admins (username, password_hash) VALUES (%s, %s)",
                        (username, generate_password_hash(password)),
                    )
            flash("Đăng ký tài khoản thành công! Vui lòng đăng nhập.", "success")
            return redirect(url_for("login"))
        except psycopg2.IntegrityError:
            flash("Tên tài khoản đã tồn tại, vui lòng chọn tên khác.", "danger")
        finally:
            conn.close()
    return render_template("register.html")


@app.route("/tai-khoan", methods=["GET", "POST"])
@login_required
def tai_khoan():
    conn = get_conn()
    try:
        if request.method == "POST":
            action = request.form.get("action")
            try:
                with conn:
                    with conn.cursor() as cur:
                        if action == "add":
                            username = request.form.get("username", "").strip()
                            password = request.form.get("password", "")
                            confirm = request.form.get("confirm_password", "")
                            if len(username) < 3 or len(password) < 4:
                                flash("Tài khoản tối thiểu 3 ký tự và mật khẩu tối thiểu 4 ký tự.", "danger")
                                return redirect(url_for("tai_khoan"))
                            if password != confirm:
                                flash("Mật khẩu xác nhận không khớp.", "danger")
                                return redirect(url_for("tai_khoan"))
                            lib = get_current_library(cur)
                            cur.execute("SELECT COUNT(*) AS c FROM admins")
                            cnt_admin = cur.fetchone()["c"]
                            if lib and lib["max_tai_khoan"] is not None and cnt_admin >= lib["max_tai_khoan"]:
                                flash(
                                    f"Gói {lib['ten_goi']} chỉ cho phép tối đa {lib['max_tai_khoan']} tài khoản thủ thư. Vui lòng nâng cấp gói tại mục Gói dịch vụ.",
                                    "warning",
                                )
                                return redirect(url_for("tai_khoan"))
                            cur.execute(
                                "INSERT INTO admins (username, password_hash) VALUES (%s, %s)",
                                (username, generate_password_hash(password)),
                            )
                            flash(f"Đã tạo tài khoản '{username}' thành công.", "success")
                        elif action == "change_password":
                            acc_id = int(request.form["id"])
                            new_pw = request.form.get("new_password", "")
                            if len(new_pw) < 4:
                                flash("Mật khẩu mới phải có ít nhất 4 ký tự.", "danger")
                                return redirect(url_for("tai_khoan"))
                            cur.execute(
                                "UPDATE admins SET password_hash = %s WHERE id = %s",
                                (generate_password_hash(new_pw), acc_id),
                            )
                            flash("Đã cập nhật mật khẩu thành công.", "success")
                        elif action == "delete":
                            acc_id = int(request.form["id"])
                            cur.execute("SELECT username FROM admins WHERE id = %s", (acc_id,))
                            target = cur.fetchone()
                            cur.execute("SELECT COUNT(*) AS c FROM admins")
                            total = cur.fetchone()["c"]
                            if not target:
                                flash("Không tìm thấy tài khoản.", "danger")
                            elif total <= 1:
                                flash("Không thể xóa tài khoản duy nhất còn lại.", "warning")
                            elif target["username"] == session.get("user"):
                                flash("Không thể tự xóa tài khoản đang đăng nhập.", "warning")
                            else:
                                cur.execute("DELETE FROM admins WHERE id = %s", (acc_id,))
                                flash(f"Đã xóa tài khoản '{target['username']}'.", "success")
            except psycopg2.IntegrityError:
                flash("Tên tài khoản đã tồn tại.", "danger")
            return redirect(url_for("tai_khoan"))

        with conn.cursor() as cur:
            library = get_current_library(cur)
            cur.execute("SELECT id, username FROM admins ORDER BY id ASC")
            ds = cur.fetchall()
    finally:
        conn.close()
    return render_template("tai_khoan.html", ds=ds, library=library, current_user=session.get("user"))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
