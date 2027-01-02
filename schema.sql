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
    id_library INTEGER REFERENCES libraries(id) ON DELETE CASCADE,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sach (
    id SERIAL PRIMARY KEY,
    id_library INTEGER REFERENCES libraries(id) ON DELETE CASCADE,
    ma_sach VARCHAR(20) NOT NULL,
    ten_sach VARCHAR(200) NOT NULL,
    tac_gia VARCHAR(150) NOT NULL,
    the_loai VARCHAR(100) NOT NULL,
    so_luong INTEGER NOT NULL DEFAULT 1 CHECK (so_luong >= 0),
    UNIQUE (id_library, ma_sach)
);

CREATE TABLE IF NOT EXISTS doc_gia (
    id SERIAL PRIMARY KEY,
    id_library INTEGER REFERENCES libraries(id) ON DELETE CASCADE,
    ma_dg VARCHAR(20) NOT NULL,
    ho_ten VARCHAR(150) NOT NULL,
    lop VARCHAR(50) NOT NULL,
    sdt VARCHAR(20),
    UNIQUE (id_library, ma_dg)
);

CREATE TABLE IF NOT EXISTS phieu_muon (
    id SERIAL PRIMARY KEY,
    id_library INTEGER REFERENCES libraries(id) ON DELETE CASCADE,
    id_sach INTEGER NOT NULL REFERENCES sach(id) ON DELETE RESTRICT,
    id_doc_gia INTEGER NOT NULL REFERENCES doc_gia(id) ON DELETE RESTRICT,
    ngay_muon DATE NOT NULL DEFAULT CURRENT_DATE,
    han_tra DATE NOT NULL,
    ngay_tra DATE,
    trang_thai VARCHAR(30) NOT NULL DEFAULT 'Đang mượn'
);

INSERT INTO plans (ma_goi, ten_goi, gia_thang, max_sach, max_doc_gia, max_tai_khoan, mo_ta) VALUES
('free', 'Free', 0, 10, 10, 1, 'Phù hợp thư viện nhỏ, dùng thử miễn phí các nghiệp vụ cơ bản.'),
('standard', 'Standard', 99000, 100, 100, 5, 'Phù hợp trường học vừa, mở rộng giới hạn sách, độc giả và thủ thư.'),
('pro', 'Pro', 249000, NULL, NULL, NULL, 'Không giới hạn quy mô dữ liệu và tài khoản, hỗ trợ ưu tiên 24/7.')
ON CONFLICT (ma_goi) DO NOTHING;

INSERT INTO libraries (ma_tv, ten_thu_vien, id_plan, ngay_het_han, trang_thai)
SELECT 'TV001', 'Thư viện Đại học Hàng hải Việt Nam', p.id, NULL, 'Hoạt động'
FROM plans p
WHERE p.ma_goi = 'free'
  AND NOT EXISTS (SELECT 1 FROM libraries WHERE ma_tv = 'TV001');
