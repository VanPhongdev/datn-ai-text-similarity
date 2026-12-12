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

const vietnameseNumber = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 });
export const formatNumber = value => vietnameseNumber.format(value);
export const formatPercent = value => value == null ? '—' : `${formatNumber(value)}%`;

// History timestamps have no UTC offset. Preserve the supplied wall clock.
export function formatCheckTime(row) {
  const value = when(row);
  const parts = value?.match(/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}:\d{2})/);
  if (!parts) return value || '—';
  const [, year, month, day, time] = parts;
  return `${day}/${month}/${year} · ${time}`;
}

export const resultPath = id => `/ket-qua?id=${id}`;
export const reportPath = id => `/bao-cao?id=${id}`;

export function documentName(row) {
  const fileName = row.ten_tap_tin_dau_vao?.trim();
  if (fileName) return fileName;
  const text = row.van_ban_goc_dau_vao?.trim().replace(/\s+/g, ' ');
  if (!text) return `Lượt kiểm tra #${row.ma_lan_kiem_tra}`;
  const chars = Array.from(text.slice(0, 202));
  return chars.length > 100 ? chars.slice(0, 100).join('') + '…' : text;
}

export const inputType = row => sourceOptions.find(([key]) => key === row.loai_nguon_dau_vao)?.[1] || 'Không rõ';

export function checkId(params) {
  const raw = params.get('id');
  return params.getAll('id').length === 1 && /^[1-9]\d*$/.test(raw) && Number.isSafeInteger(Number(raw))
    ? Number(raw) : null;
}
