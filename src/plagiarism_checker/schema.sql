PRAGMA foreign_keys = ON;

-- 1. Người dùng
CREATE TABLE IF NOT EXISTS nguoi_dung (
    ma_nguoi_dung INTEGER PRIMARY KEY AUTOINCREMENT,
    ten_dang_nhap TEXT NOT NULL UNIQUE,
    mat_khau_bam TEXT NOT NULL,
    ten_hien_thi TEXT NOT NULL,
    email TEXT UNIQUE,
    vai_tro TEXT NOT NULL DEFAULT 'user'
        CHECK (vai_tro IN ('user', 'admin')),
    trang_thai TEXT NOT NULL DEFAULT 'active'
        CHECK (trang_thai IN ('active', 'disabled')),
    ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ngay_cap_nhat DATETIME,
    lan_dang_nhap_cuoi DATETIME
);

-- 2. Tài liệu tham chiếu (thông tin chung, nội dung nằm ở phiên bản)
CREATE TABLE IF NOT EXISTS tai_lieu_tham_chieu (
    ma_tai_lieu INTEGER PRIMARY KEY AUTOINCREMENT,
    tieu_de TEXT NOT NULL,
    mo_ta TEXT,
    dang_hoat_dong INTEGER NOT NULL DEFAULT 1
        CHECK (dang_hoat_dong IN (0, 1)),
    ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ngay_cap_nhat DATETIME
);

-- 3. Phiên bản của tài liệu tham chiếu
CREATE TABLE IF NOT EXISTS phien_ban_tai_lieu (
    ma_phien_ban_tai_lieu INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_tai_lieu INTEGER NOT NULL,
    so_phien_ban INTEGER NOT NULL CHECK (so_phien_ban >= 1),
    ten_tap_tin_nguon TEXT,
    loai_nguon TEXT NOT NULL,
    van_ban_goc TEXT NOT NULL,
    van_ban_chuan_hoa TEXT NOT NULL,
    hash_noi_dung TEXT,
    ghi_chu_thay_doi TEXT,
    ma_nguoi_tao INTEGER,
    ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (ma_tai_lieu)
        REFERENCES tai_lieu_tham_chieu(ma_tai_lieu)
        ON DELETE CASCADE,
    FOREIGN KEY (ma_nguoi_tao)
        REFERENCES nguoi_dung(ma_nguoi_dung)
        ON DELETE RESTRICT,
    UNIQUE (ma_tai_lieu, so_phien_ban)
);

-- 4. Các đoạn trích từ một phiên bản tài liệu tham chiếu
CREATE TABLE IF NOT EXISTS doan_tham_chieu (
    ma_doan INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_phien_ban_tai_lieu INTEGER NOT NULL,
    loai_phan_doan TEXT NOT NULL
        CHECK (loai_phan_doan IN ('sentence', 'paragraph')),
    thu_tu_doan INTEGER NOT NULL CHECK (thu_tu_doan >= 0),
    noi_dung_goc TEXT NOT NULL,
    noi_dung_chuan_hoa TEXT NOT NULL,
    vi_tri_bat_dau INTEGER NOT NULL CHECK (vi_tri_bat_dau >= 0),
    vi_tri_ket_thuc INTEGER NOT NULL,
    FOREIGN KEY (ma_phien_ban_tai_lieu)
        REFERENCES phien_ban_tai_lieu(ma_phien_ban_tai_lieu)
        ON DELETE CASCADE,
    CHECK (vi_tri_ket_thuc > vi_tri_bat_dau)
);

-- 5. Vector nhúng của đoạn tham chiếu
CREATE TABLE IF NOT EXISTS vector_nhung (
    ma_vector_nhung INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_doan INTEGER NOT NULL,
    ten_mo_hinh TEXT NOT NULL,
    phien_ban_mo_hinh TEXT NOT NULL,
    dinh_dang_vector TEXT NOT NULL,
    da_chuan_hoa_l2 INTEGER NOT NULL DEFAULT 0
        CHECK (da_chuan_hoa_l2 IN (0, 1)),
    so_chieu INTEGER NOT NULL CHECK (so_chieu > 0),
    du_lieu_vector BLOB NOT NULL,
    ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (ma_doan)
        REFERENCES doan_tham_chieu(ma_doan)
        ON DELETE CASCADE
);

-- 6. Lần kiểm tra văn bản
CREATE TABLE IF NOT EXISTS lan_kiem_tra (
    ma_lan_kiem_tra INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_nguoi_dung INTEGER NOT NULL,
    ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ngay_hoan_thanh DATETIME,
    thoi_gian_xu_ly_ms INTEGER CHECK (thoi_gian_xu_ly_ms IS NULL OR thoi_gian_xu_ly_ms >= 0),
    trang_thai TEXT NOT NULL DEFAULT 'pending'
        CHECK (trang_thai IN ('pending', 'success', 'failed')),
    thong_bao_loi TEXT,
    loai_nguon_dau_vao TEXT NOT NULL
        CHECK (loai_nguon_dau_vao IN ('paste', 'upload')),
    ten_tap_tin_dau_vao TEXT,
    van_ban_goc_dau_vao TEXT NOT NULL,
    van_ban_chuan_hoa_dau_vao TEXT,
    so_cau_dau_vao INTEGER CHECK (so_cau_dau_vao IS NULL OR so_cau_dau_vao >= 0),
    tong_do_dai_dau_vao INTEGER CHECK (tong_do_dai_dau_vao IS NULL OR tong_do_dai_dau_vao >= 0),
    tong_do_dai_danh_dau INTEGER CHECK (tong_do_dai_danh_dau IS NULL OR tong_do_dai_danh_dau >= 0),
    diem_tong_the REAL
        CHECK (diem_tong_the IS NULL OR diem_tong_the BETWEEN 0 AND 100),
    hash_kho_tham_chieu TEXT NOT NULL,
    so_phien_ban_kho INTEGER NOT NULL,
    FOREIGN KEY (ma_nguoi_dung)
        REFERENCES nguoi_dung(ma_nguoi_dung)
        ON DELETE RESTRICT
);

-- 7. Cấu hình của lần kiểm tra (quan hệ 1-1, PK đồng thời là FK)
CREATE TABLE IF NOT EXISTS cau_hinh_lan_kiem_tra (
    ma_lan_kiem_tra INTEGER PRIMARY KEY,
    phuong_phap_tu_vung TEXT NOT NULL,
    phien_ban_phuong_phap_tu_vung TEXT NOT NULL,
    ten_mo_hinh_ngu_nghia TEXT NOT NULL,
    phien_ban_mo_hinh_ngu_nghia TEXT NOT NULL,
    phien_ban_tien_xu_ly TEXT NOT NULL,
    phien_ban_phan_doan TEXT NOT NULL,
    phien_ban_cong_thuc_diem TEXT NOT NULL,
    alpha REAL NOT NULL CHECK (alpha BETWEEN 0 AND 1),
    nguong_danh_dau REAL NOT NULL,
    don_vi_do_dai_overall TEXT NOT NULL,
    phuong_phap_tong_hop_diem TEXT NOT NULL,
    cau_hinh_nguong_json TEXT NOT NULL,
    tham_so_thuat_toan_json TEXT NOT NULL,
    cau_hinh_chay_json TEXT NOT NULL,
    FOREIGN KEY (ma_lan_kiem_tra)
        REFERENCES lan_kiem_tra(ma_lan_kiem_tra)
        ON DELETE CASCADE
);

-- 8. Các đoạn của bài nộp
CREATE TABLE IF NOT EXISTS doan_dau_vao (
    ma_doan_dau_vao INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_lan_kiem_tra INTEGER NOT NULL,
    loai_phan_doan TEXT NOT NULL
        CHECK (loai_phan_doan IN ('sentence', 'paragraph')),
    thu_tu_doan INTEGER NOT NULL CHECK (thu_tu_doan >= 0),
    noi_dung_goc TEXT NOT NULL,
    noi_dung_chuan_hoa TEXT NOT NULL,
    vi_tri_bat_dau INTEGER NOT NULL CHECK (vi_tri_bat_dau >= 0),
    vi_tri_ket_thuc INTEGER NOT NULL,
    do_dai_tinh_overall INTEGER NOT NULL CHECK (do_dai_tinh_overall >= 0),
    diem_tu_vung_tot_nhat REAL,
    diem_ngu_nghia_cosine_tot_nhat REAL,
    diem_ngu_nghia_sau_cat_tot_nhat REAL,
    diem_tong_hop_tot_nhat REAL,
    ma_doan_tham_chieu_tot_nhat INTEGER,
    dang_chu_y INTEGER NOT NULL DEFAULT 0
        CHECK (dang_chu_y IN (0, 1)),
    FOREIGN KEY (ma_lan_kiem_tra)
        REFERENCES lan_kiem_tra(ma_lan_kiem_tra)
        ON DELETE CASCADE,
    FOREIGN KEY (ma_doan_tham_chieu_tot_nhat)
        REFERENCES doan_tham_chieu(ma_doan)
        ON DELETE SET NULL,
    CHECK (vi_tri_ket_thuc > vi_tri_bat_dau)
);

-- 9. Kết quả so sánh theo từng cặp (lần kiểm tra, phiên bản tài liệu)
CREATE TABLE IF NOT EXISTS ket_qua_so_sanh (
    ma_ket_qua_so_sanh INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_lan_kiem_tra INTEGER NOT NULL,
    ma_phien_ban_tai_lieu INTEGER NOT NULL,
    diem_tu_vung_cao_nhat REAL,
    diem_ngu_nghia_cao_nhat REAL,
    diem_tong_hop_cao_nhat REAL,
    so_doan_dang_chu_y INTEGER NOT NULL DEFAULT 0
        CHECK (so_doan_dang_chu_y >= 0),
    thu_hang INTEGER CHECK (thu_hang IS NULL OR thu_hang >= 1),
    ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (ma_lan_kiem_tra)
        REFERENCES lan_kiem_tra(ma_lan_kiem_tra)
        ON DELETE CASCADE,
    FOREIGN KEY (ma_phien_ban_tai_lieu)
        REFERENCES phien_ban_tai_lieu(ma_phien_ban_tai_lieu)
        ON DELETE RESTRICT,
    UNIQUE (ma_lan_kiem_tra, ma_phien_ban_tai_lieu)
);

-- 10. Các cặp đoạn tương đồng được phát hiện
CREATE TABLE IF NOT EXISTS doan_tuong_dong (
    ma_doan_tuong_dong INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_ket_qua_so_sanh INTEGER NOT NULL,
    ma_doan_dau_vao INTEGER NOT NULL,
    ma_doan_tham_chieu INTEGER NOT NULL,
    diem_tu_vung REAL,
    diem_ngu_nghia_cosine REAL,
    diem_ngu_nghia_sau_cat REAL,
    diem_tong_hop REAL NOT NULL,
    dang_chu_y INTEGER NOT NULL DEFAULT 0
        CHECK (dang_chu_y IN (0, 1)),
    FOREIGN KEY (ma_ket_qua_so_sanh)
        REFERENCES ket_qua_so_sanh(ma_ket_qua_so_sanh)
        ON DELETE CASCADE,
    FOREIGN KEY (ma_doan_dau_vao)
        REFERENCES doan_dau_vao(ma_doan_dau_vao)
        ON DELETE CASCADE,
    FOREIGN KEY (ma_doan_tham_chieu)
        REFERENCES doan_tham_chieu(ma_doan)
        ON DELETE RESTRICT
);

-- Indexes cho các FK thường tra cứu
CREATE INDEX IF NOT EXISTS idx_phien_ban_tai_lieu
    ON phien_ban_tai_lieu(ma_tai_lieu);

CREATE INDEX IF NOT EXISTS idx_phien_ban_nguoi_tao
    ON phien_ban_tai_lieu(ma_nguoi_tao);

CREATE INDEX IF NOT EXISTS idx_doan_phien_ban
    ON doan_tham_chieu(ma_phien_ban_tai_lieu);

CREATE INDEX IF NOT EXISTS idx_vector_doan
    ON vector_nhung(ma_doan);

CREATE INDEX IF NOT EXISTS idx_lan_kiem_tra_nguoi_dung
    ON lan_kiem_tra(ma_nguoi_dung);

CREATE INDEX IF NOT EXISTS idx_doan_dau_vao_lan_kiem_tra
    ON doan_dau_vao(ma_lan_kiem_tra);

CREATE INDEX IF NOT EXISTS idx_doan_dau_vao_tham_chieu_tot_nhat
    ON doan_dau_vao(ma_doan_tham_chieu_tot_nhat);

CREATE INDEX IF NOT EXISTS idx_ket_qua_lan_kiem_tra
    ON ket_qua_so_sanh(ma_lan_kiem_tra);

CREATE INDEX IF NOT EXISTS idx_ket_qua_phien_ban
    ON ket_qua_so_sanh(ma_phien_ban_tai_lieu);

CREATE INDEX IF NOT EXISTS idx_tuong_dong_ket_qua
    ON doan_tuong_dong(ma_ket_qua_so_sanh);

CREATE INDEX IF NOT EXISTS idx_tuong_dong_doan_dau_vao
    ON doan_tuong_dong(ma_doan_dau_vao);

CREATE INDEX IF NOT EXISTS idx_tuong_dong_doan_tham_chieu
    ON doan_tuong_dong(ma_doan_tham_chieu);