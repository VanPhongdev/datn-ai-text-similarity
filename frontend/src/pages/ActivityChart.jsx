import { useEffect, useMemo, useRef, useState } from 'react';
import { Panel } from '../components/ui';
import { formatNumber } from '../utils/format';

function emptyDay(key) {
  return { key, total: 0, success: 0, pending: 0, failed: 0, unknown: 0 };
}

function groupDays(rows) {
  const groups = new Map();
  for (const row of rows) {
    const key = row.thoi_gian?.match(/^\d{4}-\d{2}-\d{2}/)?.[0] || '';
    if (!groups.has(key)) groups.set(key, emptyDay(key));
    const day = groups.get(key);
    const status = row.trang_thai;
    day.total++;
    day[['success', 'pending', 'failed'].includes(status) ? status : 'unknown']++;
  }
  const dates = [...groups.keys()].filter(Boolean).sort();
  // Calendar arithmetic only. Never convert the API timestamp to the browser zone.
  if (dates.length > 1 && rows.length < 200 && !groups.has('')) {
    const first = Date.parse(dates[0]);
    const last = Date.parse(dates.at(-1));
    const step = 86400000;
    if (last - first <= 30 * step) {
      for (let t = first + step; t < last; t += step) {
        const key = new Date(t).toISOString().slice(0, 10);
        if (!groups.has(key)) groups.set(key, emptyDay(key));
      }
    }
  }
  return [...groups.values()].sort((a, b) => a.key.localeCompare(b.key));
}

function dateLabel(key, full = true) {
  if (!key) return 'Thiếu ngày';
  const [year, month, day] = key.split('-');
  return day + '/' + month + (full ? '/' + year : '');
}

function describe(day) {
  return dateLabel(day.key) + ' · ' + day.total + ' lượt · ' + day.success + ' hoàn thành · ' +
    day.pending + ' đang xử lý · ' + day.failed + ' thất bại' + (day.unknown ? ' · ' + day.unknown + ' khác' : '');
}

const categories = [
  ['success', 'Hoàn thành'], ['pending', 'Đang xử lý'], ['failed', 'Thất bại'], ['unknown', 'Khác'],
];

function DailyBars({ days, stacked }) {
  const [selected, select] = useState(null);
  const [cursor, setCursor] = useState(0);
  const [tip, setTip] = useState(null);
  const strip = useRef(null);
  const month = days[0].key.slice(0, 7);
  const compact = month && days.length <= 7 && days.every(day => day.key.startsWith(month));
  const multipleYears = days[0].key.slice(0, 4) !== days.at(-1).key.slice(0, 4);
  const visible = tip != null;
  useEffect(() => {
    if (!visible) return;
    const dismiss = event => { if (event.key === 'Escape') setTip(null); };
    window.addEventListener('keydown', dismiss);
    return () => window.removeEventListener('keydown', dismiss);
  }, [visible]);

  const peak = Math.max(...days.map(day => day.total));
  const unit = [1, 2, 5, 10, 20, 25, 50].find(n => n * 4 >= peak);
  const max = Math.ceil(peak / unit) * unit;
  const ticks = Array.from({ length: max / unit + 1 }, (_, i) => i * unit);
  function move(event, i) {
    const next = { ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: days.length - 1 }[event.key];
    if (next == null) return;
    event.preventDefault();
    strip.current.children[Math.max(0, Math.min(days.length - 1, next))].focus();
  }
  return <>
    {compact && <p className="daily-month">Ngày trong tháng {month.slice(5)}/{month.slice(0, 4)}</p>}
    <div className="daily-plot" data-compact={!!compact} data-years={multipleYears}
      onMouseLeave={() => setTip(null)} onBlur={() => setTip(null)}>
      <div className="daily-axis" aria-hidden="true">
        {ticks.map(t => <div key={t} style={{ bottom: t / max * 100 + '%' }}><span>{t}</span></div>)}
      </div>
      <div className="daily-scroll">
        <div className="daily-bars" ref={strip} role="group" aria-label="Chọn ngày bằng phím trái và phải">
          {days.map((day, i) => <button type="button" key={day.key} aria-description={describe(day)}
            aria-pressed={selected === i} tabIndex={i === cursor ? 0 : -1}
            onKeyDown={event => move(event, i)} onMouseEnter={() => setTip(i)}
            onFocus={event => {
              setCursor(i);
              event.currentTarget.scrollIntoView({ block: 'nearest', inline: 'nearest' });
              setTip(i);
            }}
            onClick={() => { select(i); setCursor(i); setTip(i); }}>
            <span className="daily-fill" data-stacked={stacked} style={{ height: day.total / max * 100 + '%' }}>
              {stacked && categories.map(([key]) => day[key] > 0 &&
                <span key={key} data-part={key} aria-hidden="true" style={{ height: day[key] / day.total * 100 + '%' }} />)}
              <b>{day.total}</b>
            </span>
            <span className="daily-date">{dateLabel(day.key, multipleYears)}</span>
            {compact && <span className="daily-date daily-short">{day.key.slice(8)}</span>}
          </button>)}
        </div>
      </div>
      {tip != null && <div role="tooltip" className="daily-tip">{describe(days[tip])}</div>}
    </div>
    <p className="day-selection" role="status">{selected == null
      ? 'Chọn cột để xem trạng thái trong ngày.' : describe(days[selected])}</p>
  </>;
}

export default function ActivityChart({ rows, receivedAt }) {
  const days = useMemo(() => groupDays(rows), [rows]);
  const [stacked, setStacked] = useState(false);
  const [show, setShow] = useState(false);
  const hasUnknown = days.some(day => day.unknown);
  return <Panel className="activity-chart">
    <div className="ops-heading">
      <div><h2>Hoạt động theo ngày</h2>
        <p className="muted">{formatNumber(rows.length)} lượt trong tối đa 200 lượt kiểm tra gần nhất phù hợp</p>
        {receivedAt && <small>Trình duyệt nhận số liệu lúc {new Date(receivedAt).toLocaleTimeString('vi-VN')}</small>}</div>
      {days.length > 0 && <button className="button" aria-expanded={show} onClick={() => setShow(!show)}>
        {show ? 'Ẩn bảng số liệu' : 'Bảng số liệu'}
      </button>}
    </div>
    {rows.length === 200 && <p className="sample-note">Đã chạm giới hạn 200 lượt theo mã. Các ngày, nhất là ngày đầu, có thể thiếu lượt.</p>}
    {days.length > 0 ? <>
      <div className="daily-options">
        <div role="group" aria-label="Cách hiển thị lượt kiểm tra">
          {['Tổng lượt', 'Theo trạng thái'].map((label, i) => <button className="button" key={label}
            aria-pressed={stacked === !!i} onClick={() => setStacked(!!i)}>{label}</button>)}
        </div>
        {stacked && <div className="daily-key">{categories.map(([key, label]) =>
          (key !== 'unknown' || hasUnknown) && <span key={key}><i data-part={key} />{label}</span>)}</div>}
      </div>
      <DailyBars days={days} stacked={stacked} />
      {show && <div className="table-wrap daily-table" tabIndex={0} role="region" aria-label="Bảng số lượt theo ngày">
        <table><thead><tr>{['Ngày', 'Tổng lượt', 'Hoàn thành', 'Đang xử lý', 'Thất bại'].map(h => <th key={h} scope="col">{h}</th>)}
          {hasUnknown && <th scope="col">Khác</th>}</tr></thead>
          <tbody>{days.map(day => <tr key={day.key}><th scope="row">{dateLabel(day.key)}</th>
            <td>{day.total}</td><td>{day.success}</td><td>{day.pending}</td><td>{day.failed}</td>
            {hasUnknown && <td>{day.unknown}</td>}</tr>)}</tbody>
        </table>
      </div>}
    </> : <p className="muted">Chưa có dữ liệu để vẽ biểu đồ.</p>}
  </Panel>;
}
