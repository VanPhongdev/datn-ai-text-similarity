import { useLayoutEffect, useRef, useState } from 'react';
import { Bars, Donut } from '../components/charts';
import { Notice, Panel, Select, Table } from '../components/ui';
import { formatNumber, formatPercent } from '../utils/format';
import { describe, level, levels, ratio, score, sourceKey, sourceName } from './readerModel';

export function References({ data, model, choose, related }) {
  const refs = data.top_references;
  const [shown, setShown] = useState(5);
  if (!refs.length) return <Notice>Chưa có nguồn tham chiếu được xếp hạng.</Notice>;
  return <div className="reader-research">
    <Panel title="Nguồn tham chiếu">
      <p className="muted">Xếp hạng theo lượt kiểm tra. Chọn một nguồn để xem đoạn trích và các câu có cặp được lưu.</p>
      {refs.map(ref => {
        const key = sourceKey(ref);
        const rows = model.bySource.get(key) || [];
        return <details key={key} className="ranked">
          <summary>#{ref.thu_hang} · {sourceName(ref)} · Phiên bản #{ref.ma_phien_ban_tai_lieu}
            <small>{ref.so_doan_dang_chu_y} câu đánh dấu · Hybrid cao nhất {formatPercent(ref.similarity_percentage)}</small>
          </summary>
          <p>{ref.reference_text}</p>
          <p className="muted">Từ vựng cao nhất {score(ref.diem_tu_vung_cao_nhat)} · Ngữ nghĩa cao nhất {score(ref.diem_ngu_nghia_cao_nhat)}</p>
          {rows.length ? <div className="actions">
            <button className="button" onClick={() => related(key)}>Xem các câu liên quan ({rows.length})</button>
            {rows.slice(0, 5).map(i => <button className="button" key={i}
              onClick={() => choose(i, model.sentences[i].pairs.get(key))}>Câu {model.sentences[i].row.thu_tu_doan + 1}</button>)}
          </div> : <Notice>Không có cặp được lưu cho nguồn này.</Notice>}
        </details>;
      })}
    </Panel>
    {refs.length > 5 && <Select label="Số nguồn trên biểu đồ" value={shown} onChange={setShown}
      options={Array.from({ length: Math.min(10, refs.length) - 4 }, (_, i) => String(i + 5))} />}
    <Bars title="Nguồn có điểm tương đồng cao nhất" percent max={100}
      rows={refs.slice(0, shown).map(ref => ({ label: '#' + ref.thu_hang + ' · ' + sourceName(ref), value: ref.similarity_percentage }))} />
  </div>;
}

export function Metrics({ data, expanded }) {
  const { summary: s, config: c } = data;
  return <div className="reader-stats">
    <div title="Tỷ lệ tương đồng theo độ dài"><span>Độ dài<span className="stats-long"> đánh dấu</span></span>
      <strong className="length-score">{formatPercent(s.diem_tong_the)}</strong>
      <span className="length-count">{s.tong_do_dai_danh_dau}/{s.tong_do_dai_dau_vao} đơn vị</span>
    </div>
    <div><span>Câu đánh dấu</span> <strong>{s.so_cau_dang_chu_y}/{s.so_cau_dau_vao}</strong></div>
    <div>Hybrid TB theo độ dài <strong>{formatPercent(s.diem_trung_binh_ket_hop)}</strong></div>
    <div>Hybrid cao nhất <strong>{formatPercent(s.diem_ket_hop_cao_nhat)}</strong></div>
    {expanded && <div className="more-metrics">
      <span>{s.tong_do_dai_danh_dau}/{s.tong_do_dai_dau_vao} đơn vị độ dài</span>
      <span>{data.top_references.length} nguồn xếp hạng</span>
      <span>Ngưỡng {ratio(c.nguong_danh_dau)}</span>
      <span>α {score(c.alpha)}</span><span>Top-K {c.top_k}</span>
      <span>Thời gian xử lý {s.thoi_gian_xu_ly_ms == null ? '—' : formatNumber(s.thoi_gian_xu_ly_ms) + ' ms'}</span>
    </div>}
  </div>;
}

function MatrixScroll({ children }) {
  const wrap = useRef(null);
  const [more, setMore] = useState(false);
  useLayoutEffect(() => {
    const el = wrap.current;
    const update = () => setMore(el.scrollWidth - el.clientWidth - el.scrollLeft > 1);
    const observer = new ResizeObserver(update);
    observer.observe(el);
    observer.observe(el.firstElementChild);
    el.addEventListener('scroll', update);
    return () => {
      observer.disconnect();
      el.removeEventListener('scroll', update);
    };
  }, []);
  return <>
    <small className="matrix-hint" style={{ visibility: more ? 'visible' : 'hidden' }}>Cuộn ngang để xem thêm nguồn →</small>
    <div ref={wrap} className="matrix-scroll" role="region" aria-label="Ma trận điểm Hybrid" tabIndex={0}>{children}</div>
  </>;
}

export function Analysis({ data, model, current, match, choose, group, setGroup }) {
  const { sentences } = model;
  const refs = data.top_references.slice(0, 10);
  const groups = Array.from({ length: Math.ceil(sentences.length / 20) }, (_, n) => {
    const start = n * 20;
    return [String(n), `Câu ${sentences[start].row.thu_tu_doan + 1}–${sentences[Math.min(sentences.length - 1, start + 19)].row.thu_tu_doan + 1}`];
  });
  const rows = sentences.slice(group * 20, group * 20 + 20);
  const histogram = Array.from({ length: 10 }, (_, i) => ({ label: `${i * 10}–${i * 10 + 10}%`, value: 0 }));
  for (const { row } of sentences) {
    const value = row.diem_tong_hop_tot_nhat;
    if (value != null) histogram[Math.max(0, Math.min(9, Math.floor(value * 10)))].value++;
  }
  return <div className="reader-research">
    <div className="research-charts">
      <Bars title="Phân bố điểm tương đồng" rows={histogram} series={ [['value', 'Số câu theo Hybrid tốt nhất']] } />
      <Panel title="Thống kê Hybrid">
        <Donut title="Mức tương đồng theo câu" unit="câu" values={Object.entries(levels).map(([k, label]) =>
          [label, sentences.filter(s => level(s.row) === k).length, 'var(--level-' + (k === 'plain' ? 'low' : k) + ')'])} />
        <p>Hybrid trung bình theo độ dài <b>{formatPercent(data.summary.diem_trung_binh_ket_hop)}</b> · Cao nhất <b>{formatPercent(data.summary.diem_ket_hop_cao_nhat)}</b></p>
        <p>Ngưỡng {ratio(data.config.nguong_danh_dau)} · α {score(data.config.alpha)} · Top-K {data.config.top_k}</p>
        <details><summary>Cấu hình thực tế của lượt</summary>
          <pre>{JSON.stringify(data.config, null, 2)}</pre></details>
      </Panel>
    </div>
    <Panel title="Ma trận câu – nguồn">
      <div className="matrix-controls">
        <span>Hybrid cao nhất của từng câu với mỗi phiên bản. Dấu — chỉ cặp chưa lưu điểm.</span>
        {groups.length > 1 && <Select label="Nhóm câu" value={group} onChange={v => setGroup(Number(v))} options={groups} />}
      </div>
      {rows.length && refs.length ? <MatrixScroll>
        <table className="heatmap"><thead><tr><th scope="col">Câu</th>{refs.map(ref =>
          <th key={sourceKey(ref)} scope="col" title={'Phiên bản #' + ref.ma_phien_ban_tai_lieu}>{sourceName(ref)}</th>)}</tr></thead>
          <tbody>{rows.map(({ row, i, pairs }) => <tr key={i}>
            <th scope="row">Câu {row.thu_tu_doan + 1}</th>
            {refs.map(ref => {
              const pair = pairs.get(sourceKey(ref));
              const value = pair?.similarity_score;
              const label = 'Câu ' + (row.thu_tu_doan + 1) + ' · ' + sourceName(ref) + ' · ';
              return <td key={sourceKey(ref)}>{value == null ?
                <span title="Chưa lưu điểm">—<span className="sr-only"> Chưa lưu điểm</span></span> :
                <button style={{ '--heat': (6 + value * 29) + '%' }} aria-pressed={i === current && pair === match}
                  aria-label={label + ratio(value)} title={label + score(value) + ' · Đoạn ' + pair.ma_doan}
                  onClick={() => choose(i, pair)}>{ratio(value)}</button>}</td>;
            })}
          </tr>)}</tbody>
        </table>
      </MatrixScroll> : <Notice>Chưa có dữ liệu để lập ma trận.</Notice>}
    </Panel>
    <Panel title="Chi tiết từng câu">
      <Table rows={rows} columns={[
        ['Câu', item => <button className="jump-link" onClick={() => choose(item.i)}>{describe(item.row)}</button>],
        ['Văn bản', item => item.row.noi_dung_chuan_hoa],
        ['TF-IDF', item => score(item.row.diem_tu_vung_tot_nhat)],
        ['Cosine gốc', item => score(item.row.diem_ngu_nghia_cosine_tot_nhat)],
        ['Ngữ nghĩa', item => score(item.row.diem_ngu_nghia_sau_cat_tot_nhat)],
        ['Hybrid', item => score(item.row.diem_tong_hop_tot_nhat)],
      ]} />
    </Panel>
  </div>;
}
