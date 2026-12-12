import { useLayoutEffect, useRef } from 'react';
import { ArrowRight, X } from 'lucide-react';
import { Notice } from '../components/ui';
import { formatPercent } from '../utils/format';
import { describe, levels, level, score, sourceKey, sourceName } from './readerModel';

function Method({ label, value, color }) {
  return <div className="pair-method">{label} <b>{score(value)}</b>
    <span aria-hidden="true"><i style={{ width: (value ?? 0) * 100 + '%', background: 'var(--chart-' + color + ')' }} /></span>
  </div>;
}

export function Evidence({ sentence, match, setMatch, related, close, next }) {
  const { row, best } = sentence;
  const body = useRef(null);
  useLayoutEffect(() => { body.current.scrollTop = 0; }, [row, match]);
  return <>
    <div className="evidence-heading">
      <h2>Nguồn đối chiếu · Câu {row.thu_tu_doan + 1}</h2>
      {close && <button className="button" onClick={close}><X size={16} />Đóng</button>}
    </div>
    <div className="evidence-body" ref={body} tabIndex={0}>
      <div className="sentence-score"><span>{levels[level(row)]} · Hybrid tốt nhất của câu</span>
        <strong>{formatPercent(row.similarity_percentage)}</strong></div>
      {!match ? <>
        <Notice>Chưa lưu đoạn nguồn cho câu này.</Notice>
        {next && <button className="button" onClick={next}>Câu tiếp theo <ArrowRight size={16} /></button>}
      </> : <>
        {!best && <Notice>Thiếu đoạn khớp nhất. Đang hiển thị một cặp đã lưu.</Notice>}
        <section className="excerpt" key={row.thu_tu_doan + ':' + match.ma_doan}>
          <h3>{sourceName(match)}</h3>
          <small>Phiên bản #{match.ma_phien_ban_tai_lieu} · Đoạn {match.ma_doan}</small>
          <blockquote>{match.reference_text}</blockquote>
        </section>
        <section className="pair-scores">
          <h3>Điểm cặp đang xem <strong>{formatPercent(match.similarity_percentage)}</strong></h3>
          <Method label="TF-IDF" value={match.lexical_score} color={1} />
          <Method label="Ngữ nghĩa sau cắt" value={match.semantic_score} color={2} />
          <Method label="Hybrid" value={match.similarity_score} color={4} />
          <p className="raw-cosine">Cosine gốc (−1 đến 1) <b>{score(match.raw_semantic_score)}</b></p>
        </section>
        <section className="pair-list" aria-label="Các đoạn nguồn">
          <h3>Đoạn nguồn đã lưu ({row.matches.length})</h3>
          {row.matches.map(m => <button key={m.ma_doan} aria-pressed={m === match} onClick={() => setMatch(m)}>
            <b>{sourceName(m)}</b><span>{formatPercent(m.similarity_percentage)}</span>
            <small>Phiên bản #{m.ma_phien_ban_tai_lieu} · Đoạn {m.ma_doan}{best === m && ' · Tốt nhất'}</small>
          </button>)}
        </section>
        <button className="button" onClick={() => related(sourceKey(match))}>Xem các câu liên quan <ArrowRight size={15} /></button>
      </>}
    </div>
  </>;
}

export function SourceSheet({ onClose, children }) {
  const dialog = useRef(null);
  useLayoutEffect(() => {
    const node = dialog.current;
    node.showModal();
    node.querySelector('button').focus({ preventScroll: true });
    return () => node.close();
  }, []);
  function trap(event) {
    if (event.key !== 'Tab') return;
    const controls = event.currentTarget.querySelectorAll('button:enabled,[tabindex="0"]');
    const first = controls[0], last = controls[controls.length - 1];
    if (event.shiftKey && event.target === first || !event.shiftKey && event.target === last) {
      event.preventDefault();
      (event.shiftKey ? last : first).focus();
    }
  }
  return <dialog ref={dialog} className="evidence-panel source-sheet" aria-label="Nguồn đối chiếu"
    onKeyDown={trap} onCancel={e => { e.preventDefault(); onClose(); }}
    onClick={e => { if (e.target === dialog.current) onClose(); }}>{children}</dialog>;
}

export function Outline({ model, current, filters, update, close, choose }) {
  const { source, flagged, order } = filters;
  const rows = model.sentences.filter(s => (!flagged || s.row.dang_chu_y) && (!source || s.pairs.has(source)));
  if (order === 'score') rows.sort((a, b) => b.row.similarity_percentage - a.row.similarity_percentage);
  const list = useRef(null);
  useLayoutEffect(() => {
    const active = list.current.querySelector('[aria-pressed=true]');
    if (active) list.current.scrollTop = active.offsetTop - list.current.clientHeight / 3;
  }, [current, filters]);
  return <aside className="sentence-outline" aria-label="Danh sách câu">
    <header><h2>Danh sách câu ({rows.length})</h2><button className="icon" aria-label="Đóng danh sách" onClick={close}><X size={16} /></button></header>
    <div className="outline-controls">
      <label><input type="checkbox" checked={flagged} onChange={e => update({ ...filters, flagged: e.target.checked })} /> Chỉ câu đánh dấu</label>
      <button className="jump-link" onClick={() => update({ order: 'text', flagged: false, source: '' })}>Bỏ lọc</button>
      <select aria-label="Thứ tự câu" value={order} onChange={e => update({ ...filters, order: e.target.value })}>
        <option value="text">Thứ tự văn bản</option><option value="score">Điểm giảm dần</option>
      </select>
      <select aria-label="Lọc theo nguồn" value={source} onChange={e => update({ ...filters, source: e.target.value })}>
        <option value="">Tất cả nguồn</option>
        {Array.from(model.sources, ([key, ref]) => <option value={key} key={key}>{sourceName(ref)} · #{key}</option>)}
      </select>
    </div>
    <div className="outline-list" ref={list}>
      {!rows.length && <Notice>Không có câu phù hợp.</Notice>}
      {rows.map(({ i, row, pairs }) => <button key={i} aria-pressed={i === current}
        tabIndex={i === current || (rows[0].i === i && !rows.some(s => s.i === current)) ? 0 : -1}
        onKeyDown={e => {
          const b = e.currentTarget;
          const target = { ArrowDown: b.nextElementSibling, ArrowUp: b.previousElementSibling,
            Home: b.parentElement.firstElementChild, End: b.parentElement.lastElementChild }[e.key];
          if (target) { e.preventDefault(); target.focus(); }
        }}
        onClick={() => choose(i, pairs.get(source))}><b>{describe(row)}</b><small>{row.noi_dung_chuan_hoa}</small></button>)}
    </div>
  </aside>;
}
