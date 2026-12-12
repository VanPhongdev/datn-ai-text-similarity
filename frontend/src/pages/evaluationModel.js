// Keep the API's fractions untouched until rendering. All three CSVs use f1_score.
export const series = [
  ['accuracy', 'Accuracy', 'var(--chart-1)', ''],
  ['precision', 'Precision', 'var(--chart-2)', '8 4'],
  ['recall', 'Recall', 'var(--chart-3)', '3 4'],
  ['f1_score', 'F1-score', 'var(--chart-4)', ''],
];

function number(value) {
  if (typeof value === 'string' && /^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(value.trim())) value = Number(value);
  return Number.isFinite(value) && value >= 0 ? value : null;
}
function fraction(value) {
  const n = number(value);
  return n != null && n <= 1 ? n : null;
}
function text(value) {
  return typeof value === 'string' && value.trim() ? value.trim() : null;
}

function normalize(rows, kind) {
  const items = [];
  if (!Array.isArray(rows)) return { items, skipped: 0 };
  for (const raw of rows) {
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) continue;
    const row = {
      dataset: text(raw.dataset), model: text(raw.model), threshold: fraction(raw.threshold),
      lexical_weight: fraction(raw.lexical_weight), dev_f1_at_selected_threshold: fraction(raw.dev_f1_at_selected_threshold),
    };
    if (kind === 'survey' && row.threshold == null) continue;
    if (kind === 'benchmark' && (!row.model || row.dataset !== 'ViePAWS')) continue;
    for (const [key] of series) row[key] = fraction(raw[key]);
    for (const key of ['test_pairs', 'tn', 'fp', 'fn', 'tp']) {
      const value = number(raw[key]);
      row[key] = Number.isSafeInteger(value) ? value : null;
    }
    items.push(row);
  }
  return { items, skipped: rows.length - items.length };
}

export function evaluation(data) {
  const survey = normalize(data?.threshold_results, 'survey');
  // Current survey CSV has no metadata. Never join future, differently labelled series.
  const groups = new Map();
  for (const row of survey.items) {
    const label = [row.dataset ?? 'Nội bộ', row.model ?? 'TF-IDF', row.lexical_weight == null ? null : 'α ' + row.lexical_weight]
      .filter(Boolean).join(' · ');
    if (!groups.has(label)) groups.set(label, []);
    groups.get(label).push(row);
  }
  for (const rows of groups.values()) rows.sort((a, b) => a.threshold - b.threshold);
  return {
    survey: { ...survey, groups },
    benchmark: normalize(data?.viepaws_results, 'benchmark'),
    independent: normalize(data?.independent_test_results, 'independent'),
  };
}

export function leaders(rows, metric) {
  const valid = rows.filter(r => r[metric] != null);
  const max = valid.reduce((m, r) => Math.max(m, r[metric]), -1);
  return valid.filter(r => r[metric] === max);
}

const percent = new Intl.NumberFormat('vi-VN', { style: 'percent', minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const missing = '—';
export const score = value => value == null ? missing : percent.format(value);
export const decimal = (value, digits = 4) => value == null ? missing : value.toFixed(digits).replace('.', ',');
export const method = row => row.model + (row.lexical_weight == null ? '' : ' · α ' + decimal(row.lexical_weight, 2));
