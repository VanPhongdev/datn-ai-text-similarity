import { useEffect, useMemo, useRef, useState } from 'react';
import { flushSync } from 'react-dom';
import { Pagination } from '../components/ui';
import { formatCheckTime, formatNumber, formatPercent, inputType } from '../utils/format';
import { indexDocument, ratio, score, sourceKey, sourceName } from './readerModel';

function Summary({ summary: s }) {
  return <header>
    <div className="paper-line">
      <b>Similarity · Báo cáo phân tích</b>
      <span>#{s.ma_lan_kiem_tra} · {formatCheckTime(s)}</span>
    </div>
    <h2>Báo cáo kiểm tra tương đồng văn bản</h2>
    <p>{inputType(s)}{s.ten_tap_tin_dau_vao && ' · ' + s.ten_tap_tin_dau_vao}</p>
    <dl className="paper-scores">
      <div><dt>Độ dài văn bản được đánh dấu</dt>
        <dd>{formatPercent(s.diem_tong_the)}</dd>
        <dd>{formatNumber(s.tong_do_dai_danh_dau)}/{formatNumber(s.tong_do_dai_dau_vao)} đơn vị độ dài</dd></div>
      <div><dt>Câu đáng chú ý</dt>
        <dd>{s.so_cau_dang_chu_y}/{s.so_cau_dau_vao}</dd>
        <dd>Câu đánh dấu / tổng số câu</dd></div>
    </dl>
    <p className="muted">Các chỉ số hỗ trợ rà soát. Hãy đọc từng câu trong ngữ cảnh và kiểm tra cách trích dẫn nguồn.</p>
  </header>;
}

const chunk = 20;

function SentenceList({ sentences }) {
  const [page, setPage] = useState(0);
  const [printing, setPrinting] = useState(false);
  const heading = useRef(null);
  // Only expand the complete list when the browser takes its print snapshot.
  useEffect(() => {
    const before = () => flushSync(() => setPrinting(true));
    const after = () => setPrinting(false);
    window.addEventListener('beforeprint', before);
    window.addEventListener('afterprint', after);
    return () => {
      window.removeEventListener('beforeprint', before);
      window.removeEventListener('afterprint', after);
    };
  }, []);
  const start = page * chunk;
  const rows = printing ? sentences : sentences.slice(start, start + chunk);
  function change(next) {
    setPage(next);
    heading.current.focus();
    heading.current.scrollIntoView({ block: 'start' });
  }
  return <section>
    <h3 tabIndex={-1} ref={heading}>02. Bảng phân tích chi tiết theo câu</h3>
    {!rows.length && <p>Chưa có dữ liệu theo câu.</p>}
    <ol className="paper-rows" start={printing ? 1 : start + 1}>
      {rows.map(({ row: r, best }) => <li key={r.thu_tu_doan}>
        <div className="paper-line">
          <b>Câu {r.thu_tu_doan + 1} · {r.dang_chu_y ? 'Đánh dấu' : 'Không đánh dấu'}</b>
          <strong>Hybrid {formatPercent(r.similarity_percentage)}</strong>
        </div>
        <p>{r.noi_dung_goc}</p>
        <p className="muted">Nguồn khớp nhất · {best ? sourceName(best) + ' · Đoạn #' + best.ma_doan : 'Chưa lưu đoạn khớp'}</p>
        <p className="method-values">
          <span>TF-IDF {score(r.diem_tu_vung_tot_nhat)}</span>
          <span>Cosine gốc {score(r.diem_ngu_nghia_cosine_tot_nhat)}</span>
          <span>Ngữ nghĩa {score(r.diem_ngu_nghia_sau_cat_tot_nhat)}</span>
          <span>Hybrid {score(r.diem_tong_hop_tot_nhat)}</span>
        </p>
      </li>)}
    </ol>
    <Pagination page={page} setPage={change} hasNext={start + chunk < sentences.length} />
  </section>;
}

function Sources({ refs, model }) {
  const [open, setOpen] = useState(null);
  return <section>
    <h3>04. Nguồn đối chiếu</h3>
    {!refs.length && <p>Chưa có nguồn tham chiếu được xếp hạng.</p>}
    {refs.map(ref => {
      const key = sourceKey(ref);
      const related = model.bySource.get(key) || [];
      return <div key={key} className="paper-source">
        <div className="paper-line"><b>#{ref.thu_hang} · {sourceName(ref)}</b>
          <span>Hybrid cao nhất {formatPercent(ref.similarity_percentage)}</span></div>
        <p className="muted">Phiên bản #{ref.ma_phien_ban_tai_lieu} · {ref.so_doan_dang_chu_y} câu đánh dấu</p>
        <button className="button text-button" aria-expanded={open === key} onClick={() => setOpen(open === key ? null : key)}>
          {open === key ? 'Thu gọn' : 'Đoạn trích và câu liên quan'}<span className="sr-only"> {sourceName(ref)}</span>
        </button>
        {open === key && <div className="source-notes">
          <blockquote>{ref.reference_text}</blockquote>
          <p>Từ vựng cao nhất {score(ref.diem_tu_vung_cao_nhat)} · Ngữ nghĩa cao nhất {score(ref.diem_ngu_nghia_cao_nhat)}</p>
          <p>Các câu có cặp được lưu và điểm Hybrid tốt nhất với nguồn này</p>
          {related.length ? <ul tabIndex={0}>{related.map(i => {
            const sentence = model.sentences[i];
            return <li key={i}>Câu {sentence.row.thu_tu_doan + 1} · {formatPercent(sentence.pairs.get(key).similarity_percentage)}</li>;
          })}</ul> : <p>Chưa có cặp được lưu.</p>}
        </div>}
      </div>;
    })}
  </section>;
}

export default function AcademicReport({ data }) {
  const { summary: s, config: c } = data;
  const model = useMemo(() => indexDocument(data), [data]);
  return <article className="panel academic-report">
    <Summary summary={s} />
    <section><h3>01. Văn bản đầu vào</h3>
      <p className="paper-text">{s.van_ban_goc_dau_vao || data.preprocessing?.original_text || 'Chưa lưu văn bản gốc.'}</p>
    </section>
    <SentenceList sentences={model.sentences} />
    <section>
      <h3>03. Phương pháp và điểm Hybrid</h3>
      <div className="paper-line"><span>Hybrid trung bình theo độ dài</span><b>{formatPercent(s.diem_trung_binh_ket_hop)}</b></div>
      <div className="paper-line"><span>Hybrid cao nhất</span><b>{formatPercent(s.diem_ket_hop_cao_nhat)}</b></div>
      <p>Ngưỡng đánh dấu {ratio(c.nguong_danh_dau)} · α {score(c.alpha)} · Top-K {c.top_k}</p>
      <p className="muted">TF-IDF, ngữ nghĩa sau cắt và Hybrid dùng thang 0–1. Cosine gốc có thể âm.
        Tỷ lệ tổng thể dựa trên độ dài phần được đánh dấu.</p>
    </section>
    <Sources refs={data.top_references} model={model} />
  </article>;
}
