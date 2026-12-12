import { formatPercent } from '../utils/format';

export const sourceKey = row => String(row.ma_phien_ban_tai_lieu ?? row.reference_key);
export const sourceName = row => row.pair_id || row.reference_key || ('Phiên bản #' + row.ma_phien_ban_tai_lieu);
export const level = row => !row.dang_chu_y ? 'plain' : row.severity === 'high' ? 'high' : 'medium';
export const levels = { high: 'Cao', medium: 'Trung bình', plain: 'Không đánh dấu' };
export const describe = row => `Câu ${row.thu_tu_doan + 1} · ${levels[level(row)]} · ${formatPercent(row.similarity_percentage)}`;
export const ratio = n => formatPercent(n == null ? null : n * 100);
const decimal = new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 4, maximumFractionDigits: 4 });
export const score = n => n == null ? '—' : decimal.format(n);

export function indexDocument(data) {
  const rows = [...data.input_segments].sort((a, b) => a.thu_tu_doan - b.thu_tu_doan);
  const sources = new Map(data.top_references.map(ref => [sourceKey(ref), ref]));
  const bySource = new Map();
  const sentences = rows.map((row, i) => {
    const pairs = new Map();
    for (const match of row.matches) {
      const key = sourceKey(match);
      if (!sources.has(key)) sources.set(key, match);
      const previous = pairs.get(key);
      if (!previous || (match.similarity_score ?? -1) > (previous.similarity_score ?? -1)) pairs.set(key, match);
    }
    for (const key of pairs.keys()) {
      if (!bySource.has(key)) bySource.set(key, []);
      bySource.get(key).push(i);
    }
    const best = row.matches.find(m => m.ma_doan === row.ma_doan_tham_chieu_tot_nhat);
    return { row, i, best, pairs };
  });
  return { sentences, sources, bySource, first: Math.max(0, rows.findIndex(r => r.dang_chu_y)) };
}

// Python spans count Unicode code points. Never apply them to the original text.
export function highlightedParts(text, sentences) {
  if (!text) return null;
  const chars = Array.from(text);
  const parts = [];
  let end = 0;
  for (const { row, i } of sentences) {
    const { vi_tri_bat_dau: a, vi_tri_ket_thuc: b } = row;
    if (!Number.isInteger(a) || !Number.isInteger(b) || a < end || b <= a || b > chars.length) return null;
    parts.push({ before: chars.slice(end, a).join(''), text: chars.slice(a, b).join(''), i });
    end = b;
  }
  return { parts, tail: chars.slice(end).join('') };
}
