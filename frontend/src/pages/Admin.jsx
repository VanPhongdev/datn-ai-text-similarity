import { useState } from 'react';
import { api, query } from '../services/api';
import { Bars, Points } from '../components/charts';
import { Feedback, Field, Metrics, Page, Panel, Select, Table, Tabs } from '../components/ui';
import { useAction, useData } from '../hooks/requests';
import { pct, sourceLabel, sourceOptions, statuses } from '../utils/format';

const roleOptions = [['user', 'Người dùng (user)'], ['admin', 'Quản trị viên (admin)']];
const accountStatuses = [['all', 'Tất cả'], ['active', 'Hoạt động'], ['disabled', 'Vô hiệu hóa']];
const checkColumns = [
  ['Mã', 'ma_lan_kiem_tra'], ['Người dùng', row => `${row.ten_hien_thi} (${row.ten_dang_nhap})`], ['Thời gian', 'thoi_gian'],
  ['Nguồn', sourceLabel], ['Trạng thái', row => statuses[row.trang_thai]], ['Trùng lặp', row => pct(row.diem_tong_the)], ['Xử lý (ms)', 'thoi_gian_xu_ly_ms'],
];

export function Admin({ account }) {
  const [tab, setTab] = useState(0);
  const [revision, setRevision] = useState(0);
  const overview = useData('/admin/overview', revision);
  const warehouse = useData('/admin/references/overview');
  const s = overview.data, wh = warehouse.data?.stats;
  return <Page title="Dashboard Quản trị viên" description="Quản lý tài khoản, kho tài liệu tham chiếu và nhật ký kiểm tra toàn hệ thống.">
    <Feedback state={overview} /><Feedback state={warehouse} />
    {s && <Metrics items={[
      ['Tổng tài khoản', s.total_users, `${s.active_users} hoạt động`],
      ['Tổng lượt kiểm tra', s.total_checks, `${s.success_checks} hoàn thành · TB ${s.avg_overlap.toFixed(1)}%`],
      ['Tài liệu tham chiếu', wh?.total_docs ?? '—', wh && `${wh.active_docs} kích hoạt · ${wh.inactive_docs} ngừng`],
      ['Tổng phiên bản kho', wh?.total_versions ?? '—', wh && `${wh.indexed_active_segments} đoạn có vector`],
    ]} />}
    <Tabs labels={['Tổng quan & Hoạt động', 'Quản lý tài khoản & Phân quyền', 'Giám sát & Thống kê kiểm tra']} active={tab} change={setTab} />
    {tab === 0 && <AdminOverview stats={s} />}
    {tab === 1 && <AccountManagement account={account} onUpdate={() => setRevision(value => value + 1)} />}
    {tab === 2 && <Audit />}
  </Page>;
}

function AdminOverview({ stats }) {
  const checks = useData('/admin/checks?limit=5');
  const refs = useData('/admin/references?limit=5');
  return <>
    <div className="split">
      <Panel title="Phiên kiểm tra gần đây"><Feedback state={checks} />
        {checks.data && <Table columns={checkColumns} rows={checks.data} empty="Chưa có phiên kiểm tra nào được ghi nhận." />}</Panel>
      <Panel title="Tài liệu kho cập nhật gần đây"><Feedback state={refs} />
        {refs.data && <Table rows={refs.data} columns={ [['Tài liệu', 'tieu_de'], ['Nguồn', 'loai_nguon'], ['Cập nhật', 'ngay_cap_nhat'],
          ['Trạng thái', row => row.dang_hoat_dong ? 'Kích hoạt' : 'Ngừng sử dụng']] } empty="Kho tài liệu tham chiếu hiện đang trống." />}</Panel>
    </div>
    {stats && <Panel title="Thông số vận hành">
      <p>Mô hình ngữ nghĩa: <code>sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2</code></p>
      <p>Thời gian xử lý trung bình: <b>{stats.avg_latency_ms.toFixed(0)} ms</b> · Số quản trị viên: <b>{stats.admin_users}</b> · Lượt thất bại: <b>{stats.failed_checks}</b></p>
    </Panel>}
  </>;
}

function AccountManagement({ account, onUpdate }) {
  const [filters, setFilters] = useState({ search: '', role_filter: 'all', status_filter: 'all' });
  const [selection, select] = useState('');
  const [revision, setRevision] = useState(0);
  const state = useData('/admin/users' + query(filters), revision);
  const action = useAction();
  const rows = state.data || [];
  const target = rows.find(row => String(row.ma_nguoi_dung) === selection) || rows[0];
  const change = (key, value) => setFilters(old => ({ ...old, [key]: value }));
  const update = (property, value, message) => action.run(async () => {
    await api(`/admin/users/${target.ma_nguoi_dung}/${property}`, { method: 'PATCH', body: { [property]: value } });
    setRevision(old => old + 1);
    onUpdate();
  }, message);
  return <Panel title="Quản lý tài khoản">
    <div className="filters pad-bottom">
      <Field label="Tìm kiếm tài khoản"><input value={filters.search} onChange={event => change('search', event.target.value)} /></Field>
      <Select label="Vai trò" options={ [['all', 'Tất cả'], ...roleOptions] } value={filters.role_filter} onChange={value => change('role_filter', value)} />
      <Select label="Trạng thái" options={accountStatuses} value={filters.status_filter} onChange={value => change('status_filter', value)} />
    </div>
    <Feedback state={state} /><Feedback state={action} />
    {state.data && <Table rows={rows} empty="Không tìm thấy tài khoản nào phù hợp với điều kiện lọc." columns={[
      ['ID', 'ma_nguoi_dung'], ['Tên đăng nhập', 'ten_dang_nhap'], ['Tên hiển thị', 'ten_hien_thi'], ['Email', row => row.email || '—'],
      ['Vai trò', row => row.vai_tro === 'admin' ? 'Quản trị viên' : 'Người dùng'], ['Trạng thái', row => accountStatuses.find(([key]) => key === row.trang_thai)?.[1]],
      ['Lượt kiểm tra', 'so_luot_kiem_tra'], ['Trùng lặp TB', row => pct(row.diem_tb)], ['Đăng nhập cuối', row => row.lan_dang_nhap_cuoi || 'Chưa đăng nhập'],
    ]} />}
    {target && <div className="form-grid pad-top">
      <h3>Thao tác quản trị tài khoản</h3>
      <Select label="Chọn tài khoản để thay đổi quyền hoặc trạng thái" options={rows.map(row => [row.ma_nguoi_dung, `#${row.ma_nguoi_dung} · ${row.ten_dang_nhap}`])}
        value={target.ma_nguoi_dung} onChange={select} />
      <AccountControls key={`${target.ma_nguoi_dung}-${target.vai_tro}`} target={target} update={update} busy={action.busy}
        self={account.ma_nguoi_dung === target.ma_nguoi_dung} />
    </div>}
  </Panel>;
}

function AccountControls({ target, update, busy, self }) {
  const [role, setRole] = useState(target.vai_tro);
  const active = target.trang_thai === 'active';
  return <div className="split">
    <div className="align-end"><button className={active ? 'button danger' : 'button'} disabled={busy || self && active}
      onClick={() => update('status', active ? 'disabled' : 'active', 'Đã cập nhật trạng thái tài khoản.')}>
      {active ? 'Vô hiệu hóa tài khoản' : 'Kích hoạt tài khoản'}</button></div>
    <div className="actions align-end">
      <Select label="Chọn vai trò mới" options={roleOptions} value={role} onChange={setRole} />
      <button className="button primary" disabled={busy || role === target.vai_tro || self && role !== 'admin'}
        onClick={() => update('role', role, 'Đã cập nhật vai trò tài khoản.')}>Cập nhật vai trò</button>
    </div>
  </div>;
}

function Audit() {
  const [filters, setFilters] = useState({ search_query: '', status_filter: 'all', source_filter: 'all' });
  const state = useData('/admin/checks' + query({ ...filters, limit: 200 }));
  const rows = state.data || [];
  const change = (key, value) => setFilters(old => ({ ...old, [key]: value }));
  const days = new Map();
  for (const row of rows) {
    const day = row.thoi_gian.slice(0, 10);
    if (!days.has(day)) days.set(day, { label: day, success: 0, pending: 0, failed: 0 });
    days.get(day)[row.trang_thai]++;
  }
  return <>
    <Panel title="Nhật ký các lượt kiểm tra toàn hệ thống">
      <div className="filters">
        <Field label="Tìm kiếm phiên kiểm tra"><input value={filters.search_query} onChange={event => change('search_query', event.target.value)} /></Field>
        <Select label="Trạng thái xử lý" options={ [['all', 'Tất cả'], ...Object.entries(statuses)] } value={filters.status_filter} onChange={value => change('status_filter', value)} />
        <Select label="Nguồn đầu vào" options={sourceOptions} value={filters.source_filter} onChange={value => change('source_filter', value)} />
      </div>
      <Feedback state={state} />
    </Panel>
    {rows.length > 0 && <Bars title="Lượt kiểm tra theo ngày" stacked rows={[...days.values()].sort((a, b) => a.label.localeCompare(b.label))} series={Object.entries(statuses)} />}
    {state.data && <Panel><Table rows={rows} columns={checkColumns} empty="Không có lượt kiểm tra nào phù hợp với điều kiện lọc." />
      {rows.length > 0 && <p className="muted">Tính trên tối đa 200 lượt gần nhất phù hợp với bộ lọc.</p>}</Panel>}
  </>;
}

const metricLabels = [['accuracy', 'Accuracy'], ['precision', 'Precision'], ['recall', 'Recall'], ['f1', 'F1-Score']];
const thresholdMetrics = [...metricLabels.slice(0, 3), ['f1_score', 'F1-Score']];
const metricColumns = labels => labels.map(([key, name]) => [name, row => row[key] == null ? '—' : pct(row[key] * 100)]);
const metricRows = (rows, labels, title) => rows.map(row => ({
  label: String(row[title]), position: title === 'threshold' ? row.threshold : undefined,
  ...Object.fromEntries(labels.map(([key]) => [key, row[key] == null ? null : Number((row[key] * 100).toFixed(2))])),
}));

export function Methodology() {
  const [tab, setTab] = useState(0);
  const state = useData('/admin/evaluation-results');
  const data = state.data;
  return <Page title="Phương pháp & đánh giá thực nghiệm" description="Kiến trúc đối chiếu lai TF-IDF và Sentence-BERT, công thức tính điểm và kết quả đánh giá.">
    <Tabs labels={['Kiến trúc & công thức', 'Khảo sát ngưỡng', 'Đánh giá trên ViePAWS & tập độc lập']} active={tab} change={setTab} />
    {tab === 0 && <>
      <Panel title="Quy trình xử lý">
        <div className="split">
          <div><h3>Chuẩn hóa & tách câu tiếng Việt</h3><p>Chuẩn hóa Unicode NFC, tách câu, giữ vị trí ký tự và tách từ tiếng Việt bằng Underthesea.</p></div>
          <div><h3>TF-IDF & Sentence-BERT</h3><p>Nhánh từ vựng dùng TfidfVectorizer trên từ đã tách. Nhánh ngữ nghĩa dùng paraphrase-multilingual-MiniLM-L12-v2 với vector 384 chiều.</p></div>
        </div>
      </Panel>
      <Panel title="Công thức điểm lai (Hybrid Similarity)">
        <div className="formula">Hybrid(s, r) = α × Cosine<sub>TF-IDF</sub>(s, r) + (1 − α) × max(0, Cosine<sub>SBERT</sub>(s, r))</div>
        <p>Trọng số từ vựng α mặc định là 0,50. Cosine Sentence-BERT được chặn dưới tại 0 trong công thức kết hợp.</p>
        <p>Tỷ lệ trùng lặp tổng thể là tỷ lệ đơn vị/token thuộc câu đạt ngưỡng đánh dấu trên tổng số đơn vị của văn bản đầu vào.</p>
      </Panel>
      <Panel title="Phân tầng mức độ trùng lặp">
        <Metrics items={ [['Thấp', '< 20%', 'Trong giới hạn thông thường'], ['Trung bình', '20% đến dưới 50%', 'Cần rà soát nguồn trích dẫn'], ['Cao', '≥ 50%', 'Đáng chú ý']] } />
      </Panel>
    </>}
    {tab !== 0 && <Feedback state={state} />}
    {tab === 1 && data && <>
      {data.threshold_results?.length > 0 && <Points title="Khảo sát ngưỡng phân loại" percent connect="line" rows={metricRows(data.threshold_results, thresholdMetrics, 'threshold')} series={thresholdMetrics} />}
      <Panel title="Kết quả theo ngưỡng"><Table rows={data.threshold_results || []} columns={ [['Ngưỡng', 'threshold'], ...metricColumns(thresholdMetrics)] }
        empty="Không tìm thấy dữ liệu threshold_results.csv." /></Panel>
    </>}
    {tab === 2 && data && <>
      <Panel title="Kết quả trên ViePAWS (1.096 cặp kiểm thử)"><Table rows={data.viepaws_results || []}
        columns={ [['Mô hình', 'model'], ['Trọng số α (TF-IDF)', 'lexical_weight'], ['Ngưỡng tối ưu (dev)', 'threshold'], ...metricColumns(metricLabels)] }
        empty="Không tìm thấy dữ liệu viepaws_results.csv." /></Panel>
      {data.viepaws_results?.length > 0 && <Bars title="So sánh chỉ số trên ViePAWS" percent max={100} rows={metricRows(data.viepaws_results, metricLabels, 'model')} series={metricLabels} />}
      <Panel title="Kết quả trên tập kiểm thử độc lập"><Table rows={data.independent_test_results || []}
        columns={ [['Ngưỡng', 'threshold'], ...metricColumns(thresholdMetrics)] } empty="Không tìm thấy dữ liệu independent_test_results.csv." /></Panel>
    </>}
  </Page>;
}
