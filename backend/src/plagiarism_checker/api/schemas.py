"""Wire formats for HTTP requests and responses."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, PositiveInt, computed_field, field_validator

from plagiarism_checker.services.reporting import overall_level


def validate_stored_text(value):
    if isinstance(value, str) and "\x00" in value:
        raise ValueError("Giá trị chứa ký tự U+0000, PostgreSQL không thể lưu.")
    return value

Role = Literal["user", "admin"]
Status = Literal["active", "disabled"]
SourceFilter = Literal["all", "paste", "upload"]
CheckStatus = Literal["all", "pending", "success", "failed"]
ReferenceSource = Literal["all", "manual", "csv", "upload"]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("display_name", "email", "username", "content", "title", "description",
                     "source_filename", "version_note", check_fields=False)
    @classmethod
    def stored_text(cls, value):
        return validate_stored_text(value)


class Login(Payload):
    username: str
    password: str


class Registration(Login):
    email: str
    display_name: str
    confirmation: str


class Profile(Payload):
    display_name: str
    email: str


class Password(Payload):
    old_password: str
    new_password: str
    confirmation: str


class PublicAccount(BaseModel):
    ma_nguoi_dung: int
    ten_dang_nhap: str
    ten_hien_thi: str
    email: str | None
    vai_tro: Role
    trang_thai: Status
    ngay_tao: str
    ngay_cap_nhat: str | None
    lan_dang_nhap_cuoi: str | None


class AccountId(BaseModel):
    ma_nguoi_dung: int


class StatusChange(Payload):
    status: Status


class RoleChange(Payload):
    role: Role


class FilePreview(BaseModel):
    filename: str
    text: str


class Summary(BaseModel):
    ma_lan_kiem_tra: int
    ngay_tao: str
    ngay_hoan_thanh: str | None
    thoi_gian_xu_ly_ms: int | None
    trang_thai: str
    thong_bao_loi: str | None
    loai_nguon_dau_vao: str
    ten_tap_tin_dau_vao: str | None
    van_ban_goc_dau_vao: str
    so_cau_dau_vao: int
    so_cau_dang_chu_y: int
    tong_do_dai_dau_vao: int
    tong_do_dai_danh_dau: int
    diem_tong_the: float
    diem_trung_binh_ket_hop: float
    diem_ket_hop_cao_nhat: float

    @computed_field
    @property
    def overall_level(self) -> Literal["low", "medium", "high"]:
        return overall_level(self.diem_tong_the)


class HistoryTrendPoint(BaseModel):
    label: str
    value: float


class HistoryOverview(BaseModel):
    count: int
    average: float | None
    latest: str | None
    trend: list[HistoryTrendPoint]


class HistoryRow(Summary):
    alpha: float
    nguong_danh_dau: float
    top_k: int
    so_tai_lieu_khop: int


class CheckSummary(Summary):
    van_ban_chuan_hoa_dau_vao: str | None
    hash_kho_tham_chieu: str
    so_phien_ban_kho: int


class CheckConfig(BaseModel):
    alpha: float
    lexical_weight: float
    nguong_danh_dau: float
    top_k: int
    phuong_phap_tu_vung: str
    phien_ban_phuong_phap_tu_vung: str
    ten_mo_hinh_ngu_nghia: str
    phien_ban_mo_hinh_ngu_nghia: str
    phien_ban_tien_xu_ly: str
    phien_ban_phan_doan: str
    phien_ban_cong_thuc_diem: str
    don_vi_do_dai_overall: str
    phuong_phap_tong_hop_diem: str
    cau_hinh_nguong: dict
    tham_so_thuat_toan: dict


class Preprocessing(BaseModel):
    original_text: str
    normalized_text: str
    sentences: list[str]
    tokenized_sentences: list[list[str]]


class ReferenceHit(BaseModel):
    ma_phien_ban_tai_lieu: int
    reference_key: str
    pair_id: str
    category: str
    reference_text: str
    similarity_percentage: float


class Match(ReferenceHit):
    reference_index: int | None = None
    ma_doan: int
    lexical_score: float
    raw_semantic_score: float
    semantic_score: float
    similarity_score: float
    dang_chu_y: int


class RankedReference(ReferenceHit):
    diem_tu_vung_cao_nhat: float
    diem_ngu_nghia_cao_nhat: float
    diem_tong_hop_cao_nhat: float
    so_doan_dang_chu_y: int
    thu_hang: int


class Segment(BaseModel):
    ma_doan_dau_vao: int | None = None
    thu_tu_doan: int
    noi_dung_goc: str
    noi_dung_chuan_hoa: str
    vi_tri_bat_dau: int
    vi_tri_ket_thuc: int
    do_dai_tinh_overall: int
    diem_tu_vung_tot_nhat: float
    diem_ngu_nghia_cosine_tot_nhat: float
    diem_ngu_nghia_sau_cat_tot_nhat: float
    diem_tong_hop_tot_nhat: float
    similarity_percentage: float
    ma_doan_tham_chieu_tot_nhat: int | None
    dang_chu_y: int
    severity: str
    matches: list[Match]


class CheckResult(BaseModel):
    ma_lan_kiem_tra: int
    summary: CheckSummary
    config: CheckConfig
    preprocessing: Preprocessing
    input_segments: list[Segment]
    top_references: list[RankedReference]


class DocumentVersion(Payload):
    content: str
    source_type: Literal["manual", "upload"] = "manual"
    source_filename: str | None = None
    version_note: str = ""


class NewDocument(DocumentVersion):
    title: str
    description: str = ""
    active: bool = True
    version_note: str = "Khởi tạo tài liệu tham chiếu"


class Activation(Payload):
    active: bool


class SyncSelection(Payload):
    segment_ids: list[PositiveInt]


class ImportRow(BaseModel):
    filename: str
    title: str
    status: str
    message: str


class ImportPreview(ImportRow):
    content: str | None


class PendingSegment(BaseModel):
    ma_doan: int
    ma_tai_lieu: int
    tieu_de: str
    thu_tu_doan: int
    noi_dung_chuan_hoa: str


class SyncRow(BaseModel):
    ma_doan: int
    ma_tai_lieu: int
    tieu_de: str
    status: str
    message: str


class VersionId(BaseModel):
    ma_tai_lieu: int
    ma_phien_ban_tai_lieu: int
    so_phien_ban: int


class CreatedDocument(VersionId):
    tieu_de: str
    dang_hoat_dong: bool


class WarehouseOverview(BaseModel):
    stats: dict[str, int]
    sources: list[tuple[str, int]]
    timeline: list[tuple[str, int, int]]
    required: int
    ready: int


class VersionRow(BaseModel):
    ma_tai_lieu: int
    tieu_de: str
    so_phien_ban: int
    loai_nguon: str
    ten_tap_tin_nguon: str | None
    ngay_tao: str
    nguoi_tao: str
    ghi_chu_thay_doi: str | None


class DocumentRow(BaseModel):
    ma_tai_lieu: int
    tieu_de: str
    mo_ta: str | None
    dang_hoat_dong: int
    ngay_tao: str
    ngay_cap_nhat: str
    so_phien_ban_hien_co: int
    ma_phien_ban_hien_tai: int | None
    so_phien_ban_hien_tai: int
    phien_ban_moi_nhat: int | None
    loai_nguon: str
    ten_tap_tin_nguon: str
    nguoi_tao_moi_nhat: str
    cap_nhat_gan_nhat: str | None


class ReferenceSegment(BaseModel):
    ma_doan: int
    loai_phan_doan: str
    thu_tu_doan: int
    noi_dung_goc: str
    noi_dung_chuan_hoa: str
    vi_tri_bat_dau: int
    vi_tri_ket_thuc: int
    has_vector: bool


class VersionDetail(BaseModel):
    ma_phien_ban_tai_lieu: int
    so_phien_ban: int
    ten_tap_tin_nguon: str | None
    loai_nguon: str
    van_ban_goc: str
    van_ban_chuan_hoa: str
    hash_noi_dung: str | None
    ghi_chu_thay_doi: str | None
    ma_nguoi_tao: int | None
    ngay_tao: str
    nguoi_tao: str
    segments: list[ReferenceSegment]
    is_valid: bool
    validation_issues: list[str]


class DocumentDetail(BaseModel):
    ma_tai_lieu: int
    tieu_de: str
    mo_ta: str | None
    dang_hoat_dong: bool
    ngay_tao: str
    ngay_cap_nhat: str | None
    versions: list[VersionDetail]
    latest_version: VersionDetail | None
    current_segments: list[ReferenceSegment]


class AdminOverview(BaseModel):
    total_users: int
    active_users: int
    admin_users: int
    total_checks: int
    success_checks: int
    failed_checks: int
    avg_overlap: float
    avg_latency_ms: float
    total_docs: int
    active_docs: int


class AdminAccount(BaseModel):
    ma_nguoi_dung: int
    ten_dang_nhap: str
    ten_hien_thi: str
    email: str
    vai_tro: Role
    trang_thai: Status
    ngay_tao: str
    lan_dang_nhap_cuoi: str
    so_luot_kiem_tra: int
    diem_tb: float


class AdminCheck(BaseModel):
    ma_lan_kiem_tra: int
    ten_dang_nhap: str
    ten_hien_thi: str
    thoi_gian: str
    loai_nguon_dau_vao: str
    ten_tap_tin_dau_vao: str | None
    trang_thai: str
    diem_tong_the: float
    thoi_gian_xu_ly_ms: int


class EvaluationResults(BaseModel):
    threshold_results: list[dict] | None
    independent_test_results: list[dict] | None
    viepaws_results: list[dict] | None
