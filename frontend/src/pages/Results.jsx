import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Download } from 'lucide-react';
import { download, request } from '../services/api';
import { Bars, Donut } from '../components/charts';
import { Feedback, Notice, Page, Pagination, Panel, Select, Table, Tabs } from '../components/ui';
import { useAction, useData, useListPage } from '../hooks/requests';
import { overallLevel, pct, sourceLabel, statuses, when } from '../utils/format';

const segmentLabels = { high: 'Nghi ngờ cao', medium: 'Nghi ngờ trung bình', low: 'Không được đánh dấu' };
const segmentColors = { high: '#b83c43', medium: '#b96c18', low: '#8a9ab2' };
const ratio = score => score == null ? '—' : pct(score * 100);
const candidateKey = row => row.ma_phien_ban_tai_lieu ?? row.reference_key;

function Overall({ summary }) {
  const score = summary.diem_tong_the;
  const [level, label] = overallLevel(summary.overall_level);
  return <section className={`overall ${level}`}>
    <div><span>Tỷ lệ trùng lặp tổng thể</span><strong>{pct(score)}</strong></div>
    <div><b>{label}</b><p>{summary.so_cau_dang_chu_y}/{summary.so_cau_dau_vao} câu cần đối chiếu.</p></div>
  </section>;
}

function highlightedParts(text, input) {
  const chars = Array.from(text);
  let cursor = 0;
  const parts = [];
  const ordered = [...input].sort((a, b) => a.vi_tri_bat_dau - b.vi_tri_bat_dau);
  for (const segment of ordered) {
    const start = Math.max(cursor, segment.vi_tri_bat_dau);
    const end = Math.min(chars.length, segment.vi_tri_ket_thuc);
    if (start > cursor) parts.push({ text: chars.slice(cursor, start).join('') });
    parts.push({ segment, text: end > start ? chars.slice(start, end).join('') : segment.noi_dung_chuan_hoa });
    cursor = Math.max(cursor, end);
  }
  if (cursor < chars.length) parts.push({ text: chars.slice(cursor).join('') });
  return parts;
}

function Highlight({ text, segments }) {
  return <Panel title="Văn bản đầu vào và các câu nghi ngờ">
    <div className="legend">{Object.entries(segmentLabels).map(([key, label]) => <span key={key}><i style={{ background: segmentColors[key] }} />{label}</span>)}</div>
    <div className="document">{text ? highlightedParts(text, segments).map((part, index) => {
      const seg = part.segment;
      if (!seg) return <span key={index}>{part.text}</span>;
      const title = `Câu #${seg.thu_tu_doan + 1} · Điểm tương đồng: ${pct(seg.similarity_percentage)}`;
      return seg.dang_chu_y
        ? <mark key={index} className={seg.severity === 'high' ? 'high' : 'medium'} title={title}>{part.text}<sup>[{seg.similarity_percentage.toFixed(0)}%]</sup></mark>
        : <span key={index} title={title}>{part.text}</span>;
    }) : 'Không có nội dung văn bản.'}</div>
  </Panel>;
}

function SegmentDetails({ segments }) {
  const [filter, setFilter] = useState('flagged');
  const [sort, setSort] = useState('score');
  const counts = Object.keys(segmentLabels).map(key => [segmentLabels[key], segments.filter(row => (row.dang_chu_y ? row.severity : 'low') === key).length, segmentColors[key]]);
  const sorted = segments.filter(row => filter === 'all' || row.dang_chu_y)
    .sort((a, b) => sort === 'score' ? b.diem_tong_hop_tot_nhat - a.diem_tong_hop_tot_nhat : a.thu_tu_doan - b.thu_tu_doan);
  return <>
    {segments.length > 0 && <Donut title="Phân bố mức độ tương đồng theo câu" values={counts} unit="câu" />}
    <Panel title="Chi tiết theo câu">
      <div className="filters pad-bottom">
        <Select label="Phạm vi câu hiển thị" options={ [['flagged', 'Chỉ hiển thị câu nghi ngờ'], ['all', 'Hiển thị tất cả các câu']] } value={filter} onChange={setFilter} />
        <Select label="Thứ tự sắp xếp" options={ [['score', 'Điểm cao đến thấp'], ['text', 'Theo thứ tự trong văn bản']] } value={sort} onChange={setSort} />
      </div>
      {!sorted.length && <Notice tone="success">Không có câu nào cần đối chiếu. Bạn có thể chuyển sang chế độ “Hiển thị tất cả các câu” để xem điểm đối chiếu chi tiết.</Notice>}
      {sorted.map(seg => <details key={seg.thu_tu_doan} open={Boolean(seg.dang_chu_y)}>
        <summary>Câu #{seg.thu_tu_doan + 1} · {segmentLabels[seg.dang_chu_y ? seg.severity : 'low']} · {pct(seg.similarity_percentage)}
          <small>{Array.from(seg.noi_dung_chuan_hoa).slice(0, 85).join('')}</small></summary>
        <p><b>Nội dung câu đầu vào</b> {seg.noi_dung_goc}</p>
        <p className="muted">Từ vựng {ratio(seg.diem_tu_vung_tot_nhat)} · Ngữ nghĩa (cosine) {ratio(seg.diem_ngu_nghia_cosine_tot_nhat)}</p>
        {!seg.matches.length && <Notice>Không tìm thấy đoạn tham chiếu tương ứng.</Notice>}
        <div className="source-list">{seg.matches.map((match, index) => <article key={index}>
          <b>#{index + 1} · {match.pair_id} · {pct(match.similarity_percentage)}</b>
          <small>{match.dang_chu_y ? 'Cần đối chiếu' : 'Không được đánh dấu'} · Từ vựng {ratio(match.lexical_score)} · Ngữ nghĩa (cosine) {ratio(match.raw_semantic_score)}</small>
          <p>{match.reference_text}</p>
        </article>)}</div>
      </details>)}
    </Panel>
  </>;
}

const refsColumns = [['Hạng', 'thu_hang'], ['Mã tài liệu', 'pair_id'], ['Số câu cần đối chiếu', 'so_doan_dang_chu_y'], ['Điểm cao nhất', row => pct(row.similarity_percentage)]];

function References({ rows }) {
  const [shown, setShown] = useState(5);
  if (!rows.length) return <Notice>Chưa có tài liệu tham chiếu nào được xếp hạng cho lần kiểm tra này.</Notice>;
  return <>
    {rows.length > 5 && <Select label="Số nguồn hiển thị" value={shown} onChange={setShown}
      options={Array.from({ length: Math.min(10, rows.length) - 4 }, (_, index) => String(index + 5))} />}
    <Bars title="Nguồn có điểm tương đồng cao nhất" percent max={100}
      rows={rows.slice(0, shown).map(row => ({ label: `#${row.thu_hang} · ${row.pair_id}`, value: row.similarity_percentage }))} />
    <Panel title="Tài liệu tham chiếu khớp nhất">
      <Table rows={rows} columns={refsColumns} />
      {rows.map(row => <details key={row.thu_hang}>
        <summary>#{row.thu_hang} · {row.pair_id} · {pct(row.similarity_percentage)}</summary>
        <p>Số câu cần đối chiếu với nguồn này: {row.so_doan_dang_chu_y}</p><p>{row.reference_text}</p>
      </details>)}
    </Panel>
  </>;
}

function Analysis({ segments, references }) {
  const [start, setStart] = useState(0);
  const refs = references.slice(0, 10);
  const window = segments.slice(start, Number(start) + 20);
  const groups = Array.from({ length: Math.ceil(segments.length / 20) }, (_, index) => {
    const first = index * 20;
    return [String(first), `Câu ${segments[first].thu_tu_doan + 1}–${segments[Math.min(segments.length, first + 20) - 1].thu_tu_doan + 1}`];
  });
  const scores = window.map(seg => refs.map(ref => {
    const matches = seg.matches.filter(match => candidateKey(match) === candidateKey(ref));
    return matches.length ? Math.max(...matches.map(match => match.similarity_score)) : null;
  }));
  const histogram = Array.from({ length: 10 }, (_, index) => ({ label: `${index * 10}–${index * 10 + 10}%`, value: 0 }));
  for (const seg of segments) histogram[Math.min(9, Math.max(0, Math.trunc(seg.diem_tong_hop_tot_nhat * 10)))].value++;
  return <>
    <Panel title="Điểm tương đồng theo câu và nguồn tham chiếu">
      {groups.length > 1 && <Select label="Nhóm câu" value={start} onChange={setStart} options={groups} />}
      {scores.some(row => row.some(score => score !== null)) ? <>
        <div className="table-wrap"><table className="heatmap"><thead><tr><th>Câu</th>
          {refs.map(ref => <th key={ref.thu_hang} title={ref.pair_id}>#{ref.thu_hang}</th>)}</tr></thead>
          <tbody>{window.map((seg, index) => <tr key={seg.thu_tu_doan}><th>Câu {seg.thu_tu_doan + 1}</th>
            {scores[index].map((score, i) => <td key={i} title={score === null ? 'Chưa lưu điểm' : `${refs[i].pair_id} · ${ratio(score)}`}
              style={score === null ? undefined : { backgroundColor: `rgba(54, 93, 169, ${.12 + score * .76})`, color: score > .65 ? 'white' : undefined }}>
              {score === null ? '—' : ratio(score)}</td>)}</tr>)}</tbody></table></div>
        <p className="muted">Ô trống là cặp chưa lưu điểm.</p>
      </> : <Notice>{!refs.length || !window.length ? 'Chưa có cặp câu và nguồn tham chiếu để lập ma trận.' : 'Chưa lưu điểm giữa nhóm câu này và các nguồn đã xếp hạng.'}</Notice>}
    </Panel>
    {segments.length ? <Bars title="Phân bố điểm tương đồng" rows={histogram} series={ [['value', 'Số câu']] } />
      : <Notice>Chưa có câu nào để thống kê điểm tương đồng.</Notice>}
  </>;
}

export function Results({ selection, select }) {
  const recent = useData(selection ? null : '/checks?limit=1');
  const id = selection?.id ?? recent.data?.[0]?.ma_lan_kiem_tra;
  const detail = useData(id && !selection?.result ? `/checks/${id}` : null);
  const data = selection?.result || detail.data;
  const [tab, setTab] = useState(0);
  return <Page title="Kết quả kiểm tra trùng lặp"
    actions={<><Link className="button" to="/kiem-tra-moi">Kiểm tra mới</Link>
      <Link className="button" to="/lich-su">Tra cứu lịch sử</Link>
      {id && <Link className="button primary" to="/bao-cao" onClick={() => { if (!selection) select(id); }}>Xuất báo cáo</Link>}</>}>
    <Feedback state={recent} /><Feedback state={detail} />
    {!id && recent.data && <Panel><Notice>Chưa có kết quả kiểm tra nào được chọn hoặc lưu trong hệ thống.</Notice>
      <Link className="button primary" to="/kiem-tra-moi">Đi tới trang Nộp văn bản</Link></Panel>}
    {data && <>
      <p className="muted">Lần kiểm tra #{id} · {when(data.summary)} · {sourceLabel(data.summary)} · {statuses[data.summary.trang_thai]}</p>
      <Overall summary={data.summary} />
      <Highlight text={data.summary.van_ban_chuan_hoa_dau_vao || ''} segments={data.input_segments} />
      <Tabs labels={['Đoạn văn bản nghi ngờ trùng lặp', 'Tài liệu tham chiếu khớp nhất', 'Phân tích điểm']} active={tab} change={setTab} />
      {tab === 0 && <SegmentDetails key={id} segments={data.input_segments} />}
      {tab === 1 && <References key={id} rows={data.top_references} />}
      {tab === 2 && <Analysis key={id} segments={data.input_segments} references={data.top_references} />}
      <p className="muted">Tỷ lệ tổng thể cho biết phần văn bản cần đối chiếu. Hãy xem nguồn tham chiếu trước khi kết luận về một đoạn văn.</p>
    </>}
  </Page>;
}

async function loadMarkdown(path, options) {
  return (await request(path, options)).text();
}

export function Report({ selection, select }) {
  const [page, setPage] = useState(0);
  const recent = useListPage('/checks', page);
  const rows = recent.rows;
  const id = selection?.id ?? rows[0]?.ma_lan_kiem_tra;
  const detail = useData(id ? `/checks/${id}` : null);
  const [preview, setPreview] = useState(false);
  const path = `/checks/${id}/report?format=`;
  const markdown = useData(preview && id ? path + 'md' : null, 0, loadMarkdown);
  const exportFile = useAction();
  const data = detail.data;
  const options = rows.map(row => [row.ma_lan_kiem_tra,
    `#${row.ma_lan_kiem_tra} · ${when(row)} · ${pct(row.diem_tong_the)} · ${sourceLabel(row)}`]);
  if (id != null && !rows.some(row => row.ma_lan_kiem_tra === id)) options.unshift([id, `Lần kiểm tra #${id}`]);
  return <Page title="Báo cáo kiểm tra" description="Xem báo cáo của lượt kiểm tra và tải Markdown, HTML để in PDF hoặc bảng câu CSV.">
    <Feedback state={recent} />
    {recent.data && !page && !id && <Panel><Notice>Chưa có lượt kiểm tra nào được lưu để tạo báo cáo.</Notice>
      <Link className="button primary" to="/kiem-tra-moi">Thực hiện kiểm tra mới</Link></Panel>}
    {(options.length > 0 || page > 0) && <Panel>
      {options.length > 0 && <Select label="Chọn lượt kiểm tra để xuất báo cáo" value={id}
        onChange={value => select(Number(value))} options={options} />}
      <Pagination page={page} setPage={setPage} hasNext={recent.hasNext} loading={recent.loading} />
    </Panel>}
    <Feedback state={detail} />
    {data && <>
      <Overall summary={data.summary} />
      <Panel title={`Tóm tắt báo cáo #${id}`}>
        <p className="muted">{sourceLabel(data.summary)}</p>
        <div className="actions">
          { [['md', 'Tải báo cáo Markdown', `bao_cao_kiem_tra_${id}.md`], ['html', 'Tải báo cáo HTML', `bao_cao_kiem_tra_${id}.html`], ['csv', 'Tải bảng câu CSV', `chi_tiet_cau_${id}.csv`]].map(([format, label, name]) =>
            <button key={format} className="button" disabled={exportFile.busy} onClick={() => exportFile.run(() => download(path + format, name))}><Download size={16} />{label}</button>)}
          <Link className="button primary" to="/ket-qua" onClick={() => select(id)}>Mở trang Kết quả</Link>
        </div>
        <Feedback state={exportFile} />
      </Panel>
      <Panel title="Bảng phân tích chi tiết theo câu"><Table rows={data.input_segments} columns={[
        ['Câu', row => row.thu_tu_doan + 1], ['Nội dung', 'noi_dung_goc'], ['Điểm tương đồng', row => pct(row.similarity_percentage)],
        ['Cần đối chiếu', row => row.dang_chu_y ? 'Có' : 'Không'], ['Nguồn khớp nhất', row => row.matches[0]?.pair_id || 'N/A'],
      ]} /></Panel>
      <Panel title="Bảng tổng hợp tài liệu tham chiếu khớp nhất"><Table rows={data.top_references} columns={refsColumns}
        empty="Không có tài liệu tham chiếu nào được xếp hạng trong lượt kiểm tra này." /></Panel>
      <Panel><details onToggle={event => setPreview(event.currentTarget.open)}><summary>Xem trước nội dung báo cáo Markdown</summary>
        <Feedback state={markdown} />{markdown.data && <pre className="document">{markdown.data}</pre>}</details></Panel>
    </>}
  </Page>;
}
