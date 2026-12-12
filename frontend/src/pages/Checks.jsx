import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { FileText, Trash2 } from 'lucide-react';
import { api, query } from '../services/api';
import { Feedback, Field, Notice, Page, Pagination, Panel, Select } from '../components/ui';
import { useData } from '../hooks/requests';
import { documentName, formatCheckTime, formatNumber, formatPercent, inputType, reportPath, resultPath, sourceOptions, statuses } from '../utils/format';
import ExportActions from './ExportActions';
import './library.css';

const defaults = { search_query: '', source_type: 'all', min_score: '0', max_score: '100' };
export const initialHistory = { filters: defaults, page: 0 };
const pageSize = 12;

function validate({ min_score: min, max_score: max }) {
  const valid = n => /^\d+(?:[.,]\d+)?$/.test(n) && Number(n.replace(',', '.')) <= 100;
  if (!valid(min) || !valid(max)) return 'Nhập hai tỷ lệ từ 0 đến 100%.';
  if (Number(min.replace(',', '.')) > Number(max.replace(',', '.'))) return 'Tỷ lệ tối thiểu phải nhỏ hơn hoặc bằng tỷ lệ tối đa.';
}

function Filters({ draft, change, clear, error }) {
  const [expanded, setExpanded] = useState(false);
  const active = draft.source_type !== 'all' || draft.min_score !== '0' || draft.max_score !== '100';
  return <form className="library-filters" role="search" onSubmit={event => event.preventDefault()}>
    <Field label="Tìm kiếm"><input type="search" value={draft.search_query} placeholder="Mã lượt, nội dung, tên tệp"
      onChange={event => change('search_query', event.target.value)} /></Field>
    <button type="button" className="button filter-toggle" aria-expanded={expanded || !!error} aria-controls="history-options"
      onClick={() => setExpanded(!expanded)} disabled={!!error}>{expanded || error ? 'Ẩn bộ lọc' : active ? 'Bộ lọc đang bật' : 'Bộ lọc'}</button>
    <div id="history-options" data-open={expanded || !!error}>
      <Select label="Nguồn đầu vào" options={sourceOptions} value={draft.source_type} onChange={value => change('source_type', value)} />
      {['min_score', 'max_score'].map(key => <Field key={key} label={key === 'min_score' ? 'Tối thiểu (%)' : 'Tối đa (%)'}>
        <input inputMode="decimal" value={draft[key]} onChange={event => change(key, event.target.value)}
          aria-invalid={!!error} aria-describedby={error ? 'range-error' : undefined} />
      </Field>)}
    </div>
    <button type="button" className="button clear-filters" onClick={clear}>Xóa bộ lọc</button>
    {error && <p id="range-error" role="alert">{error}</p>}
  </form>;
}

function Overview({ stats }) {
  const [open, setOpen] = useState(false);
  return <div className="library-stats">
    <div className="actions">
      <strong>{formatNumber(stats.count)} lượt kiểm tra</strong>
      <span>Trung bình <b>{formatPercent(stats.average)}</b></span>
      <span className="history-latest">Gần nhất {formatCheckTime({ ngay_tao: stats.latest })}</span>
      {stats.trend.length > 1 && <button className="button text-button" aria-expanded={open}
        aria-label="Tỷ lệ trùng lặp theo thời gian" onClick={() => setOpen(!open)}>
        <span className="tab-full">Tỷ lệ trùng lặp theo thời gian</span><span className="tab-short">Xu hướng</span>
      </button>}
    </div>
    {open && <ol tabIndex={0} aria-label="Các lượt hoàn thành theo thời gian">{stats.trend.map(({ label, value }, i) =>
      <li key={i}><span>{formatCheckTime({ ngay_tao: label })}</span><meter min="0" max="100" value={value} aria-label={label} />
        <b>{formatPercent(value)}</b></li>)}</ol>}
  </div>;
}

function CheckRows({ rows, remove }) {
  return rows.map(row => {
    const id = row.ma_lan_kiem_tra;
    return <article key={id} className="library-row" aria-labelledby={'doc-' + id}>
      <FileText aria-hidden="true" size={20} />
      <div>
        <h2 id={'doc-' + id}><Link to={resultPath(id)} title="Xem kết quả">{documentName(row)}</Link></h2>
        <div className="library-meta"><span>#{id}</span><span>{formatCheckTime(row)}</span>
          <span>{inputType(row)}</span><span>{statuses[row.trang_thai] || row.trang_thai}</span></div>
      </div>
      <div className="library-score">
        <strong><span className="sr-only">Tỷ lệ theo độ dài </span>{formatPercent(row.diem_tong_the)}</strong>
        <small>{row.so_cau_dang_chu_y}/{row.so_cau_dau_vao} câu đánh dấu</small>
      </div>
      <div className="actions">
        <Link className="button text-button" to={reportPath(id)}>Báo cáo</Link>
        <button className="button danger" title={'Xóa lượt #' + id} aria-label={'Xóa lượt #' + id} onClick={() => remove(row)}>
          <Trash2 size={16} aria-hidden="true" />
        </button>
      </div>
    </article>;
  });
}

function DeleteDialog({ row, cancel, complete }) {
  const dialog = useRef(null);
  const pending = useRef(null);
  const [state, setState] = useState({});
  const id = row.ma_lan_kiem_tra;
  useLayoutEffect(() => {
    const modal = dialog.current;
    modal.showModal();
    return () => {
      pending.current?.abort();
      modal.close();
    };
  }, []);

  async function confirm() {
    if (pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    setState({ busy: true });
    try {
      await api('/checks/' + id, { method: 'DELETE', signal: controller.signal });
      if (!controller.signal.aborted) complete(id);
    } catch (error) {
      if (!controller.signal.aborted) {
        pending.current = null;
        setState({ error });
      }
    }
  }
  function trap(event) {
    if (event.key !== 'Tab') return;
    event.preventDefault();
    const [safe, danger] = dialog.current.querySelectorAll('button');
    (document.activeElement === safe ? danger : safe).focus();
  }
  return <dialog ref={dialog} className="delete-check" onKeyDown={trap} aria-labelledby="delete-title"
    aria-describedby="delete-info" onCancel={event => { event.preventDefault(); if (!pending.current) cancel(); }}>
    <h2 id="delete-title">Xóa lượt kiểm tra #{id}?</h2>
    <div id="delete-info"><strong>{documentName(row)}</strong>
      <p>Kết quả và báo cáo của lượt này sẽ bị xóa khỏi lịch sử. Bạn không thể hoàn tác thao tác này.</p></div>
    <Feedback state={state} loading="Đang xóa lượt kiểm tra…" />
    <div className="actions">
      <button className="button" aria-disabled={state.busy} onClick={() => !pending.current && cancel()}>Hủy</button>
      <button className="button danger" aria-disabled={state.busy} onClick={confirm}>{state.error ? 'Thử xóa lại' : 'Xóa'}</button>
    </div>
  </dialog>;
}

export function HistoryPage({ history, setHistory, selection, select }) {
  const { filters, page } = history;
  const [draft, setDraft] = useState(filters);
  const [revision, refresh] = useState(0);
  const [statsRevision, refreshStats] = useState(0);
  const [target, setTarget] = useState(null);
  const [deleted, setDeleted] = useState(null);
  const anchor = useRef(null);
  const error = validate(draft);
  const pending = draft !== filters;
  const params = { ...filters, search_query: filters.search_query.trim(),
    min_score: Number(filters.min_score.replace(',', '.')), max_score: Number(filters.max_score.replace(',', '.')) };
  const state = useData('/checks' + query({ ...params, limit: pageSize, offset: page * pageSize }), revision);
  const overview = useData('/checks/overview' + query({ ...params, include_trend: true }), statsRevision);
  const rows = state.data || [];
  const count = overview.data?.count;
  const filtered = params.search_query || params.source_type !== 'all' || params.min_score || params.max_score !== 100;
  const setPage = next => {
    setHistory({ filters, page: next });
    anchor.current.focus();
    anchor.current.scrollIntoView({ block: 'start' });
  };

  useEffect(() => {
    if (!pending || error) return;
    const timer = setTimeout(() => setHistory({ filters: draft, page: 0 }), 350);
    return () => clearTimeout(timer);
  }, [draft, pending, error, setHistory]);

  useEffect(() => {
    if (page && count <= page * pageSize) setHistory({ filters, page: Math.max(0, Math.ceil(count / pageSize) - 1) });
  }, [count, filters, page, setHistory]);

  function change(key, value) {
    setDeleted(null);
    const next = { ...draft, [key]: value };
    setDraft(next);
    if (key === 'source_type' && !validate(next)) setHistory({ filters: next, page: 0 });
  }
  function clear() {
    setDeleted(null);
    setDraft(defaults);
    setHistory(initialHistory);
  }
  function complete(id) {
    setTarget(null);
    setDeleted(id);
    if (selection?.id === id) select(null);
    if (rows.length === 1 && page) setPage(page - 1);
    refresh(n => n + 1);
    refreshStats(n => n + 1);
    requestAnimationFrame(() => anchor.current?.focus());
  }
  return <Page title="Lịch sử kiểm tra" description="Tìm lại tài liệu để tiếp tục đọc và đối chiếu nguồn."
    actions={<ExportActions key={query(params) + ':' + revision} disabled={pending || !rows.length}
      files={[{ path: '/checks/export.csv' + query(params), name: 'lich_su_kiem_tra.csv', label: 'Tải CSV lịch sử' }]} />}>
    <Panel className="library">
      <Filters {...{ draft, change, clear, error }} />
      <div className="library-results" ref={anchor} tabIndex={-1} aria-label="Danh sách lượt kiểm tra" role="region">
        {deleted && <Notice tone="success">Đã xóa lượt kiểm tra #{deleted}.</Notice>}
        {pending ? !error && <div role="status">Đang áp dụng bộ lọc…</div> : <>
          <Feedback state={overview} loading="Đang tải tổng quan…" />
          {overview.error && <button className="button" onClick={() => refreshStats(n => n + 1)}>Thử lại tổng quan</button>}
          {count > 0 && <Overview key={query(params)} stats={overview.data} />}
          <Feedback state={state} loading="Đang tải lịch sử…" />
          {state.error && <button className="button" onClick={() => refresh(n => n + 1)}>Thử lại danh sách</button>}
          <CheckRows rows={rows} remove={setTarget} />
          {state.data && !rows.length && !page && <div className="library-empty">
            {filtered ? <><h2>Không có kết quả phù hợp</h2><button className="button" onClick={clear}>Bỏ tất cả bộ lọc</button></>
              : <><h2>Bạn chưa có lượt kiểm tra nào</h2><Link className="button primary" to="/kiem-tra-moi">Kiểm tra mới</Link></>}
          </div>}
          <Pagination page={page} setPage={setPage} hasNext={(page + 1) * pageSize < count} loading={state.loading} />
        </>}
      </div>
    </Panel>
    {target && <DeleteDialog row={target} cancel={() => setTarget(null)} complete={complete} />}
  </Page>;
}
