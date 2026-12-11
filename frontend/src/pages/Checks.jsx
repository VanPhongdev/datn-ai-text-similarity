import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, Download, FilePlus2, FileText, Search, Trash2 } from 'lucide-react';
import { api, download, multipart, query } from '../services/api';
import { Feedback, Field, FilePreview, Metrics, Notice, Page, Pagination, Panel, Select, Tabs } from '../components/ui';
import { useAction, useData, useFilePreview } from '../hooks/requests';
import { overallLevel, pct, sourceLabel, sourceOptions, when } from '../utils/format';
import { Points } from '../components/charts';

const sample = 'Trí tuệ nhân tạo đang phát triển nhanh chóng. Các kỹ thuật học sâu dùng mạng nơ-ron nhân tạo giúp phân tích dữ liệu hiệu quả hơn. Chiều nay sinh viên khoa Công nghệ thông tin tham gia buổi bảo vệ đồ án tốt nghiệp tại hội trường.';
const excerpt = (text, limit) => {
  const chars = Array.from(text.trim().replace(/\s+/g, ' '));
  return chars.length > limit ? chars.slice(0, limit).join('') + '…' : chars.join('');
};

function CheckRows({ rows, choose, remove, busy }) {
  return <div className="check-rows">{rows.map(row => <article key={row.ma_lan_kiem_tra} className="check-row">
    <div className="check-icon"><FileText size={19} /></div>
    <div className="check-text">
      <strong>Lần kiểm tra #{row.ma_lan_kiem_tra}</strong>
      <small>{when(row)} · {sourceLabel(row)}</small>
      <p>{excerpt(row.van_ban_goc_dau_vao, remove ? 130 : 120)}</p>
      <small>{row.so_cau_dang_chu_y}/{row.so_cau_dau_vao} câu cần đối chiếu</small>
    </div>
    <div className="check-score"><span className="score-pill">{pct(row.diem_tong_the)}</span>
      <small>{overallLevel(row.overall_level)[1].split(' — ')[0]}</small></div>
    <div className="actions">
      <button className="button text-button" onClick={() => choose(row.ma_lan_kiem_tra, '/ket-qua')}>Xem kết quả <ArrowRight size={15} /></button>
      {remove && <>
        <button className="button" onClick={() => choose(row.ma_lan_kiem_tra, '/bao-cao')}>Báo cáo</button>
        <button className="button danger" disabled={busy} onClick={() => remove(row.ma_lan_kiem_tra)}><Trash2 size={15} />Xóa</button>
      </>}
    </div>
  </article>)}</div>;
}

export function Home({ select }) {
  const state = useData('/checks?limit=5');
  const overview = useData('/checks/overview');
  const navigate = useNavigate();
  const rows = state.data || [];
  return <Page title="Trang chủ"
    description="Kiểm tra văn bản, xem các đoạn cần đối chiếu và tra cứu kết quả trước đây."
    actions={<Link className="button primary" to="/kiem-tra-moi"><FilePlus2 size={18} />Kiểm tra mới</Link>}>
    <Feedback state={overview} />
    <Metrics items={ [['Lượt đã kiểm tra', overview.data?.count ?? '—'], ['Trùng lặp trung bình', pct(overview.data?.average)]] } />
    <Panel title="Lượt kiểm tra gần đây">
      <Feedback state={state} />
      {state.data && (rows.length ? <CheckRows rows={rows} choose={(id, path) => { select(id); navigate(path); }} />
        : <Notice>Chưa có lượt kiểm tra nào. Nhấn Kiểm tra mới để bắt đầu.</Notice>)}
    </Panel>
  </Page>;
}

export function Submit({ select, draft, setDraft }) {
  const [mode, setMode] = useState(0);
  const preview = useFilePreview();
  const action = useAction();
  const navigate = useNavigate();
  const text = mode ? preview.data?.text || '' : draft;
  const estimate = text.normalize('NFC').replace(/[\p{White_Space}\u001c-\u001f]+/gu, ' ').replace(/^ | $/g, '');
  return <Page title="Kiểm tra văn bản mới" description="Dán văn bản hoặc tải tệp TXT, DOCX lên để kiểm tra độ tương đồng.">
    <Panel className="editor-panel">
      <Tabs labels={['Nhập / dán văn bản', 'Tải tệp (.txt, .docx)']} active={mode} change={index => { setMode(index); action.clear(); }} />
      <form className="form-grid" onSubmit={event => {
        event.preventDefault();
        action.run(async () => {
          if (!text.trim()) throw new Error('Vui lòng nhập nội dung hoặc tải lên tệp hợp lệ trước khi kiểm tra.');
          const result = await api('/checks', { method: 'POST', body: multipart([mode ? ['file', preview.file] : ['text', draft]]) });
          select(result.ma_lan_kiem_tra, result);
          navigate('/ket-qua');
        });
      }}>
        <fieldset disabled={action.busy} className="form-grid">
          {mode ? <FilePreview preview={preview} /> : <>
            <div className="actions">
              <button type="button" className="button" onClick={() => setDraft(sample)}>Nạp văn bản mẫu</button>
              <button type="button" className="button" onClick={() => setDraft('')}>Xóa nội dung</button>
            </div>
            <Field label="Nội dung văn bản cần kiểm tra"><textarea className="large-input" value={draft} onChange={event => setDraft(event.target.value)}
              placeholder="Dán hoặc nhập đoạn văn bản tiếng Việt cần kiểm tra trùng lặp…" /></Field>
          </>}
        </fieldset>
        <div className="editor-footer">
          <small>Ước lượng đầu vào: <b>{Array.from(estimate).length}</b> ký tự · <b>{estimate ? estimate.split(' ').length : 0}</b> từ</small>
          <button className="button primary" disabled={action.busy || preview.loading && mode === 1}><Search size={17} />Kiểm tra trùng lặp</button>
        </div>
        <Feedback state={action} loading="Đang phân tích văn bản và lưu kết quả kiểm tra…" />
      </form>
    </Panel>
  </Page>;
}

export function HistoryPage({ selection, select }) {
  const [filters, setFilters] = useState({ search_query: '', source_type: 'all', min_score: 0, max_score: 100 });
  const [page, setPage] = useState(0);
  const [revision, setRevision] = useState(0);
  const params = query(filters);
  const pageSize = 12;
  const state = useData('/checks' + query({ ...filters, limit: pageSize, offset: page * pageSize }), revision);
  const overview = useData('/checks/overview' + query({ ...filters, include_trend: true }), revision);
  const action = useAction();
  const navigate = useNavigate();
  const rows = state.data || [];
  const stats = overview.data;
  const change = (key, value) => { setPage(0); setFilters(old => ({ ...old, [key]: value })); };
  return <Page title="Tra cứu lịch sử kiểm tra" description="Tìm kiếm, lọc và mở lại các lần kiểm tra đã thực hiện.">
    <form className="panel filters" onSubmit={event => event.preventDefault()}>
      <Field label="Tìm kiếm"><input value={filters.search_query} placeholder="Mã lượt, nội dung hoặc tên tệp" onChange={event => change('search_query', event.target.value)} /></Field>
      <Select label="Nguồn đầu vào" options={sourceOptions} value={filters.source_type} onChange={value => change('source_type', value)} />
      <Field label="Điểm tối thiểu (%)"><input type="range" min={0} max={filters.max_score} step={5} value={filters.min_score} onChange={event => change('min_score', Number(event.target.value))} /><output>{filters.min_score}%</output></Field>
      <Field label="Điểm tối đa (%)"><input type="range" min={filters.min_score} max={100} step={5} value={filters.max_score} onChange={event => change('max_score', Number(event.target.value))} /><output>{filters.max_score}%</output></Field>
    </form>
    <Feedback state={overview} />
    {stats?.count > 0 && <>
      <Metrics items={ [['Số lần kiểm tra', stats.count], ['Tỷ lệ trùng lặp TB', pct(stats.average)],
        ['Lần kiểm tra gần nhất', stats.latest]] } />
      {stats.trend.length >= 2 && <Points title="Tỷ lệ trùng lặp theo thời gian" percent rows={stats.trend} />}
    </>}
    <Feedback state={state} />
    {(rows.length > 0 || page > 0 || stats?.count > 0) ?
      <Panel title="Danh sách các lần kiểm tra">
        <div className="actions pad-bottom">
          <button className="button" disabled={action.busy} onClick={() => action.run(() => download('/checks/export.csv' + params, 'lich_su_kiem_tra.csv'))}><Download size={16} />Tải CSV lịch sử</button>
        </div>
        <Feedback state={action} />
        <CheckRows rows={rows} busy={action.busy}
          choose={(id, path) => { select(id); navigate(path); }}
          remove={id => action.run(async () => {
            await api(`/checks/${id}`, { method: 'DELETE' });
            if (selection?.id === id) select(null);
            if (rows.length === 1 && page > 0) setPage(page - 1);
            setRevision(value => value + 1);
          })} />
        <Pagination page={page} setPage={setPage} hasNext={(page + 1) * pageSize < (stats?.count ?? 0)}
          loading={state.loading || action.busy} />
      </Panel>
    : state.data && <Panel><Notice>Chưa tìm thấy lần kiểm tra nào phù hợp với điều kiện lọc.</Notice>
      <Link className="button primary" to="/kiem-tra-moi">Thực hiện kiểm tra mới</Link></Panel>}
  </Page>;
}
