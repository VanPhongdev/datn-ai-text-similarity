import { useEffect, useState } from 'react';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import { Printer } from 'lucide-react';
import { request } from '../services/api';
import { Feedback, Notice, Page, Pagination, Select } from '../components/ui';
import { useData, useListPage } from '../hooks/requests';
import { checkId, documentName, reportPath, resultPath } from '../utils/format';
import AcademicReport from './AcademicReport';
import ExportActions from './ExportActions';
import Reader from './Reader';

function useCheckId(selection, select, allowSubmitted = true) {
  const [params] = useSearchParams();
  const raw = params.get('id');
  const [revision, setRevision] = useState(0);
  const recent = useData(raw === null && !selection ? '/checks?limit=1' : null, revision);
  const fallback = selection?.id ?? recent.data?.[0]?.ma_lan_kiem_tra;
  const id = checkId(params);
  const submitted = allowSubmitted && selection?.id === id ? selection.result : null;
  const detail = useData(id && !submitted ? `/checks/${id}` : null, revision);
  const result = submitted || detail.data;
  const data = result?.ma_lan_kiem_tra === id && result.summary.ma_lan_kiem_tra === id ? result : null;
  useEffect(() => {
    if (data && id !== selection?.id) select(id);
    if (selection?.id === id && [403, 404].includes(detail.error?.status)) select(null);
  }, [id, data, selection?.id, select, detail.error]);
  const message = raw !== null && !id ? 'Mã lượt kiểm tra không hợp lệ.'
    : result && !data ? 'Kết quả trả về không khớp mã lượt kiểm tra.'
    : recent.data && !fallback ? 'Chưa có lượt kiểm tra nào được lưu.' : null;
  return { data, id, redirect: raw === null && fallback, status: <>
    <Feedback state={recent} /><Feedback state={detail} />
    {message && <Notice tone={raw === null ? 'info' : 'error'}>{message}</Notice>}
    {(recent.error || (detail.error && ![403, 404].includes(detail.error.status))) &&
      <button className="button" onClick={() => setRevision(r => r + 1)}>Thử lại</button>}
    {!data && !recent.loading && !detail.loading && <div className="actions">
      <Link className="button primary" to="/kiem-tra-moi">Kiểm tra mới</Link>
      <Link className="button" to="/lich-su">Xem lịch sử</Link>
    </div>}
  </> };
}

export function Results(props) {
  const { data, id, redirect, status } = useCheckId(props.selection, props.select);
  if (redirect) return <Navigate replace to={resultPath(redirect)} />;
  return data ? <Reader key={id} data={data} /> : <Page title="Kết quả kiểm tra">{status}</Page>;
}

function ReportPicker({ id, summary }) {
  const [page, setPage] = useState(0);
  const [revision, retry] = useState(0);
  const recent = useListPage('/checks', page, {}, revision, 12);
  const navigate = useNavigate();
  const options = recent.rows.map(row => [row.ma_lan_kiem_tra, '#' + row.ma_lan_kiem_tra + ' · ' + documentName(row)]);
  if (!options.some(([key]) => key === id)) options.unshift([id, '#' + id + (summary ? ' · ' + documentName(summary) : '')]);
  return <div className="report-picker">
    <Select label="Chọn lượt kiểm tra" value={id} onChange={value => navigate(reportPath(value))} options={options} />
    <Feedback state={recent} loading="Đang tải danh sách lượt…" />
    {recent.error && <button className="button" onClick={() => retry(n => n + 1)}>Thử lại danh sách</button>}
    <Pagination page={page} setPage={setPage} hasNext={recent.hasNext} loading={recent.loading} />
  </div>;
}

async function loadMarkdown(path, options) {
  return (await request(path, options)).text();
}

function Markdown({ path, open, toggle }) {
  const [revision, retry] = useState(0);
  const preview = useData(open ? path + 'md' : null, revision, loadMarkdown);
  return <section className="panel report-preview">
    <button className="button text-button" aria-expanded={open} onClick={() => toggle(!open)}>Xem trước nội dung báo cáo Markdown</button>
    <Feedback state={preview} loading="Đang tải bản xem trước…" />
    {preview.error && <button className="button" onClick={() => retry(n => n + 1)}>Thử lại bản xem trước</button>}
    {preview.data && <pre tabIndex={0}>{preview.data}</pre>}
  </section>;
}

export function Report({ selection, select }) {
  const { data, id, redirect, status } = useCheckId(selection, select, false);
  const [preview, setPreview] = useState(false);
  if (redirect) return <Navigate replace to={reportPath(redirect)} />;
  const path = '/checks/' + id + '/report?format=';
  const files = [
    { short: 'HTML', label: 'Tải báo cáo HTML', path: path + 'html', name: 'bao_cao_kiem_tra_' + id + '.html' },
    { short: 'Markdown', label: 'Tải báo cáo Markdown', path: path + 'md', name: 'bao_cao_kiem_tra_' + id + '.md' },
    { short: 'CSV', label: 'Tải bảng câu CSV', path: path + 'csv', name: 'chi_tiet_cau_' + id + '.csv' },
  ];
  return <Page title="Báo cáo phân tích" description={data && documentName(data.summary)}
    actions={data && <Link className="button" to={resultPath(id)} aria-label="Mở trang Kết quả">
      <span className="tab-full">Mở trang Kết quả</span><span className="tab-short">Kết quả</span>
    </Link>}>
    {id && <div className="report-tools">
      <ReportPicker id={id} summary={data?.summary} />
      {data && <ExportActions key={id} files={files}>
        <button className="button" onClick={() => window.print()}><Printer size={16} aria-hidden="true" />In</button>
      </ExportActions>}
    </div>}
    {status}
    {data && <>
      <AcademicReport key={id} data={data} />
      <Markdown key={path} path={path} open={preview} toggle={setPreview} />
    </>}
  </Page>;
}
