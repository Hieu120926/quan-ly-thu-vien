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

INSERT INTO sach (ma_sach, ten_sach, tac_gia, the_loai, so_luong) VALUES
('S001', 'Giáo trình Điện toán đám mây', 'PGS.TS Huỳnh Quyết Thắng', 'Công nghệ thông tin', 10),
('S002', 'Lập trình Python cơ bản', 'Nguyễn Văn A', 'Lập trình', 8),
('S003', 'Cơ sở dữ liệu SQL nâng cao', 'Trần Thị B', 'Cơ sở dữ liệu', 6),
('S004', 'Thiết kế và quản trị mạng', 'Lê Văn C', 'Mạng máy tính', 5),
('S005', 'Phân tích thiết kế hệ thống', 'Phạm Minh D', 'Công nghệ phần mềm', 7)
ON CONFLICT (ma_sach) DO NOTHING;

INSERT INTO doc_gia (ma_dg, ho_ten, lop, sdt) VALUES
('DG001', 'Nguyễn Minh Anh', 'CNT65ĐH', '0912345678'),
('DG002', 'Trần Hoàng Nam', 'CNT65ĐH', '0987654321'),
('DG003', 'Lê Thu Hà', 'KTP65ĐH', '0905123456'),
('DG004', 'Phạm Quốc Bảo', 'CNT64ĐH', '0933456789')
ON CONFLICT (ma_dg) DO NOTHING;

INSERT INTO phieu_muon (id_sach, id_doc_gia, ngay_muon, han_tra, trang_thai)
SELECT s.id, d.id, CURRENT_DATE - INTERVAL '3 days', CURRENT_DATE + INTERVAL '11 days', 'Đang mượn'
FROM sach s, doc_gia d
WHERE s.ma_sach = 'S001' AND d.ma_dg = 'DG001'
  AND NOT EXISTS (SELECT 1 FROM phieu_muon);

INSERT INTO phieu_muon (id_sach, id_doc_gia, ngay_muon, han_tra, trang_thai)
SELECT s.id, d.id, CURRENT_DATE - INTERVAL '10 days', CURRENT_DATE - INTERVAL '2 days', 'Đang mượn'
FROM sach s, doc_gia d
WHERE s.ma_sach = 'S002' AND d.ma_dg = 'DG002'
  AND (SELECT COUNT(*) FROM phieu_muon) = 1;

INSERT INTO phieu_muon (id_sach, id_doc_gia, ngay_muon, han_tra, ngay_tra, trang_thai)
SELECT s.id, d.id, CURRENT_DATE - INTERVAL '14 days', CURRENT_DATE - INTERVAL '4 days', CURRENT_DATE - INTERVAL '5 days', 'Đã trả'
FROM sach s, doc_gia d
WHERE s.ma_sach = 'S003' AND d.ma_dg = 'DG003'
  AND (SELECT COUNT(*) FROM phieu_muon) = 2;
