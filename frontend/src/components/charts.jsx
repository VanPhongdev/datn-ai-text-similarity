import { Panel } from './ui';

const colors = ['var(--chart-1)', 'var(--chart-2)', 'var(--chart-3)', 'var(--chart-4)'];

export function Bars({ title, rows, series = [['value', 'Số lượng']], max, percent = false, stacked = false }) {
  const totals = row => series.reduce((sum, [key]) => sum + (row[key] || 0), 0);
  const bound = max || Math.max(1, ...rows.flatMap(row => stacked ? totals(row) : series.map(([key]) => row[key] || 0)));
  return <Panel title={title}>
    {series.length > 1 && <div className="legend">{series.map(([, label], i) => <span key={label}><i style={{ background: colors[i] }} />{label}</span>)}</div>}
    <div className="bars">{rows.map((row, index) => <div key={index} className="bar-row">
      <span>{row.label}</span>{stacked ? <div className="bar-series">
        <div className="bar-track stacked">{series.map(([key, label], i) => row[key] > 0 &&
          <div key={key} title={`${label}: ${row[key]}`} aria-label={`${label}: ${row[key]}`}
            style={{ width: `${100 * row[key] / bound}%`, background: colors[i] }} />)}</div>
        <small>{totals(row)}</small>
      </div> : <div>{series.map(([key, label], i) => row[key] != null &&
        <div className="bar-series" key={key} title={label}><div className="bar-track">
          <div style={{ width: `${Math.max(0, Math.min(100, row[key] * 100 / bound))}%`, background: colors[i] }} />
        </div><small>{percent ? Number(row[key]).toFixed(2) + '%' : row[key]}</small></div>)}</div>}
    </div>)}</div>
  </Panel>;
}

export function Donut({ title, values, unit }) {
  const total = values.reduce((sum, [, count]) => sum + count, 0);
  let previous = 0;
  const stops = values.map(([, value, color]) => {
    const end = previous + (total ? 100 * value / total : 0);
    const valueStop = `${color} ${previous}% ${end}%`;
    previous = end;
    return valueStop;
  });
  return <Panel title={title}>
    <div className="donut-layout">
      <div className="donut" style={{ background: total ? `conic-gradient(${stops.join(',')})` : 'var(--line)' }}>
        <div><strong>{total}</strong><small>{unit}</small></div>
      </div>
      <div className="legend vertical">{values.map(([label, count, color]) =>
        <span key={label}><i style={{ background: color }} />{label}<strong>{count}</strong></span>)}</div>
    </div>
  </Panel>;
}

export function Points({ title, rows, max = 100, percent = false, series = [['value', 'Giá trị']], connect }) {
  if (!rows.length) return null;
  const order = rows.map(row => row.position ?? Date.parse(row.label));
  const dates = order.every(Number.isFinite);
  const lo = Math.min(...order), hi = Math.max(...order);
  const position = index => dates && hi > lo ? ((order[index] - lo) / (hi - lo)) * 100
    : rows.length === 1 ? 50 : 100 * index / (rows.length - 1);
  const grid = [1, .75, .5, .25, 0];
  return <Panel title={title}>
    {series.length > 1 && <div className="legend">{series.map(([, label], i) => <span key={label}><i style={{ background: colors[i] }} />{label}</span>)}</div>}
    <div className="plot">
      {grid.map(mark => <div key={mark} className="gridline" style={{ bottom: `${mark * 100}%` }}>
        <span>{Number((mark * max).toFixed(2))}{percent && '%'}</span>
      </div>)}
      {connect && <svg className="plot-lines" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        {series.map(([key], i) => <polyline key={key} fill="none" stroke={colors[i]} strokeWidth="2"
          vectorEffect="non-scaling-stroke" points={rows.flatMap((row, index) => {
            if (row[key] == null) return [];
            const x = position(index), y = 100 - 100 * row[key] / max;
            return connect === 'step' && index > 0
              ? [`${x},${100 - 100 * rows[index - 1][key] / max}`, `${x},${y}`]
              : [`${x},${y}`];
          }).join(' ')} />)}
      </svg>}
      {rows.map((row, index) => series.map(([key, label], seriesIndex) => row[key] != null &&
        <button type="button" className="plot-point" key={`${index}-${key}`}
          style={{ left: `${position(index)}%`, bottom: `${100 * row[key] / max}%`, background: colors[seriesIndex] }}
          title={`${row.label} · ${label}: ${row[key]}${percent ? '%' : ''}`}
          aria-label={`${row.label} · ${label}: ${row[key]}${percent ? '%' : ''}`} />))}
    </div>
    <div className="plot-labels"><span>{rows[0].label}</span>{rows.length > 1 && <span>{rows.at(-1).label}</span>}</div>
  </Panel>;
}
