import { useId, useLayoutEffect, useRef, useState } from 'react';
import { decimal, leaders, method, score, series } from './evaluationModel';

function Marker({ index, x, y, r }) {
  const props = { fill: 'currentColor', stroke: 'var(--surface)', strokeWidth: 1.2 };
  if (index === 1) return <rect {...props} x={x-r} y={y-r} width={2*r} height={2*r} rx={1} />;
  if (index === 2) return <polygon {...props} points={[[x,y-r-1],[x+r+1,y+r+1],[x-r-1,y+r+1]].join(' ')} />;
  if (index === 3) return <rect {...props} x={x-r} y={y-r} width={2*r} height={2*r} transform={'rotate(45 '+x+' '+y+')'} />;
  return <circle {...props} cx={x} cy={y} r={r} />;
}

function Values({ row, tip = false }) {
  return <div className={tip ? 'sci-tip' : 'sci-values'} role={tip ? 'tooltip' : undefined}>
    <span>{tip ? 'Xem nhanh' : 'Đã chọn'} · Ngưỡng <b>{decimal(row.threshold)}</b></span>
    {series.map(([key, label, color]) => <span key={key} style={{ '--series': color }}>{label}
      <b data-metric={key}>{score(row[key])}</b></span>)}
  </div>;
}

function pathFor(rows, key, x, y) {
  let path = '';
  let join = false;
  rows.forEach(row => {
    if (row[key] == null) { join = false; return; }
    path += (join ? 'L' : 'M') + x(row) + ' ' + y(row[key]) + ' ';
    join = true;
  });
  return path;
}

export function ThresholdChart({ rows, group, selected, select, hidden, setHidden }) {
  const host = useRef(null);
  const help = useId();
  const [width, resize] = useState(0);
  const [hover, setHover] = useState(null);
  const [tip, setTip] = useState(false);
  useLayoutEffect(() => {
    const observer = new ResizeObserver(([entry]) => resize(entry.contentRect.width));
    observer.observe(host.current);
    return () => observer.disconnect();
  }, []);
  const available = series.filter(([key]) => rows.some(r => r[key] != null));
  const visible = available.filter(([key]) => !hidden.includes(key));
  const enabled = key => !visible.length || !hidden.includes(key);
  const active = hover ?? selected;
  const current = rows[active] ?? rows[selected];
  const min = rows[0].threshold, max = rows.at(-1).threshold;
  const compact = width < 580;
  const height = compact ? 262 : 360;
  const left = 44, right = Math.max(left + 1, width - 24);
  const bottom = height - 34;
  const x = row => left + (right - left) * (max === min ? .5 : (row.threshold - min) / (max - min));
  const y = value => bottom - (bottom - 14) * value;
  let previous = -Infinity;
  const labels = rows.filter((row, i) => {
    const px = x(row);
    if (i && i !== rows.length - 1 && (px - previous < 56 || right - px < 56)) return false;
    previous = px;
    return true;
  });
  const nearest = e => {
    const px = e.clientX - e.currentTarget.getBoundingClientRect().left;
    return rows.reduce((best, row, i) => Math.abs(x(row) - px) < Math.abs(x(rows[best]) - px) ? i : best, 0);
  };
  function close() { setHover(null); setTip(false); }
  function keys(e) {
    if (e.key === 'Escape') { close(); return; }
    const next = { ArrowLeft: selected - 1, ArrowDown: selected - 1, ArrowRight: selected + 1,
      ArrowUp: selected + 1, Home: 0, End: rows.length - 1 }[e.key];
    if (next == null) return;
    e.preventDefault();
    setHover(null);
    setTip(true);
    select(Math.min(rows.length - 1, Math.max(0, next)));
  }
  const describe = rows[selected];
  return <>
    <div className="sci-legend" role="group" aria-label="Các đường chỉ số">
      {series.map(([key, label, color, dash], index) => {
        const has = available.some(([name]) => name === key);
        const on = has && enabled(key);
        return <button key={key} type="button" aria-pressed={on} disabled={!has}
          aria-disabled={on && visible.length <= 1}
          onClick={() => {
            if (on && visible.length <= 1) return;
            setHidden(on ? (visible.length ? [...hidden, key] : [key]) : hidden.filter(k => k !== key));
          }}>
          <svg width="27" height="16" aria-hidden="true" style={{ color }}>
            <path d="M0 8H27" stroke="currentColor" strokeWidth="2" strokeDasharray={dash} />
            <Marker index={index} x={13} y={8} r={4} />
          </svg>{label}
        </button>;
      })}
      <button className="sci-reset" onClick={() => setHidden([])}>Hiện tất cả</button>
    </div>
    <div className="sci-plot" role="slider" tabIndex={0} ref={host} aria-label={'Ngưỡng khảo sát · ' + group}
      aria-valuemin={min} aria-valuemax={max} aria-valuenow={describe.threshold} aria-describedby={help}
      aria-valuetext={[decimal(describe.threshold), ...series.map(([k,l]) => l + ' ' + score(describe[k]))].join(', ')}
      onKeyDown={keys} onBlur={close} onPointerLeave={close} onPointerCancel={close}
      onPointerMove={e => { if (e.pointerType === 'mouse') { setHover(nearest(e)); setTip(true); } }}
      onClick={e => { select(nearest(e)); setHover(null); setTip(e.nativeEvent.pointerType !== 'touch'); }}>
      {width > 0 && <svg width="100%" height={height} aria-hidden="true">
        {[0,.2,.4,.6,.8,1].map(t => <g key={t}>
          <line x1={left} x2={right} y1={y(t)} y2={y(t)} stroke="var(--line)" />
          <text x={left-9} y={y(t)+4} textAnchor="end">{t*100}%</text>
        </g>)}
        {labels.map((row, i) => <text key={i} className="sci-tick" textAnchor="middle" x={x(row)} y={bottom+22}>
          {decimal(row.threshold, 4).replace(/(,\d\d)0+$/, '$1')}</text>)}
        {active !== selected && <line x1={x(describe)} x2={x(describe)} y1="10" y2={bottom} stroke="var(--primary)" strokeWidth="2" />}
        <line x1={x(current)} x2={x(current)} y1="10" y2={bottom} stroke="var(--secondary)" strokeDasharray="4 4" />
        {series.map(([key,,color,dash], i) => enabled(key) && available.includes(series[i]) && <g key={key} data-series={key} style={{ color }}>
          <path d={pathFor(rows,key,x,y)} fill="none" stroke={color} strokeWidth={i===3 ? 3 : 2.3} strokeDasharray={dash} />
          {rows.map((r,j) => r[key] != null && <g key={j} data-index={j}>
            <Marker index={i} x={x(r)} y={y(r[key])} r={active === j ? 5.5 : 3.8} />
          </g>)}
        </g>)}
      </svg>}
      {!compact && tip && <div className="sci-float" style={x(current) < width/2 ? { right: 12 } : { left: 52 }}>
        <Values row={current} tip />
      </div>}
    </div>
    <p id={help} className="sci-help">Ngưỡng · Chọn một mốc hoặc dùng phím ← →, Home và End.</p>
    <Values row={describe} />
  </>;
}

export function ComparisonChart({ rows, metric, change }) {
  const [focus, setFocus] = useState(null);
  const winners = leaders(rows, metric);
  const tipId = useId();
  const label = series.find(([key]) => key === metric)[1];
  const tied = winners.length > 1;
  return <>
    <div className="sci-controls" role="group" aria-label="Chỉ số so sánh">
      {series.map(([key, name]) => <button key={key} aria-pressed={metric === key}
        onClick={() => change(key)}>{name}</button>)}
    </div>
    <h3>{label} trên ViePAWS</h3>
    {!winners.length ? <p role="status">Chưa có số liệu {label} để so sánh.</p> :
      <div className="sci-bars" role="group" aria-label={'ViePAWS · ' + label + ' từ 0 đến 100%'}>
        <div className="sci-scale" aria-hidden="true">{[0,25,50,75,100].map(v => <span key={v}>{v}%</span>)}</div>
        {rows.map((row,i) => <div key={i} className="sci-bar" data-best={rows.length > 1 && winners.includes(row)}>
          <button aria-describedby={focus === i ? tipId : undefined} onFocus={() => setFocus(i)} onBlur={() => setFocus(null)}
            onPointerEnter={e => e.pointerType === 'mouse' && setFocus(i)} onPointerLeave={e => { if (e.pointerType === 'mouse') setFocus(null); }}
            onKeyDown={e => { if (e.key === 'Escape') setFocus(null); }} onClick={() => setFocus(i)}>
            <span>{method(row)}{winners.includes(row) && rows.length > 1 &&
              <small>{tied ? 'Đồng hạng cao nhất' : 'Cao nhất'}</small>}</span>
            <span className="sci-track">{row[metric] != null && <span style={{ transform: `scaleX(${row[metric]})` }} />}</span>
            <b>{score(row[metric])}</b>
          </button>
          {focus === i && <div className="sci-bar-tip" id={tipId} role="tooltip">{method(row)} · {label} {score(row[metric])} · Ngưỡng {decimal(row.threshold)}</div>}
        </div>)}
      </div>}
  </>;
}
