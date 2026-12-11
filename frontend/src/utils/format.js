export const statuses = { success: 'Hoàn thành', pending: 'Đang xử lý', failed: 'Thất bại' };
export const sourceOptions = [['all', 'Tất cả'], ['paste', 'Dán văn bản'], ['upload', 'Tải tệp lên']];
export const referenceSources = [['all', 'Tất cả'], ['csv', 'Dữ liệu CSV'], ['manual', 'Nhập trực tiếp'], ['upload', 'Tệp tải lên']];
export const pct = value => value == null ? '—' : `${Number(value).toFixed(2)}%`;
const overallLabels = {
  high: 'Mức độ trùng lặp cao — Đáng chú ý',
  medium: 'Mức độ trùng lặp trung bình — Cần rà soát',
  low: 'Mức độ trùng lặp thấp',
};
export const overallLevel = level => [level, overallLabels[level]];
export const sourceLabel = row => (row.loai_nguon_dau_vao === 'upload' && row.ten_tap_tin_dau_vao)
  ? `Tải tệp lên: ${row.ten_tap_tin_dau_vao}`
  : sourceOptions.find(([key]) => key === row.loai_nguon_dau_vao)?.[1] || 'Không rõ';
export const when = row => row.ngay_hoan_thanh || row.ngay_tao;
export const displayTitle = title => title?.replace(/^manual:/, '');
