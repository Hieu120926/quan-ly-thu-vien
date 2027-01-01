# Quản lý thư viện (Flask + Supabase + Render)

Tài khoản đăng nhập mặc định (tự tạo ở lần chạy đầu):
- **Tài khoản:** `admin`
- **Mật khẩu:** `admin123`

## Biến môi trường trên Render
- `DATABASE_URL`: chuỗi kết nối PostgreSQL từ Supabase (**Transaction pooler** URI, nhớ thay `[YOUR-PASSWORD]` bằng mật khẩu DB thật).
- `SECRET_KEY`: chuỗi bí mật bất kỳ (ví dụ tự sinh trên Render).

## Chạy triển khai
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`
