import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, ArrowRight, CheckCircle2, Database, Users, FileCheck, Timer } from 'lucide-react';
import { query } from '../services/api';
export { Methodology } from './Methodology';
import { Metrics, Panel, Table, Tabs } from '../components/ui';
import { formatCheckTime, formatNumber } from '../utils/format';
import ActivityChart from './ActivityChart';
import { AccountManagement, Audit, CheckLog, LoadState, useAdminData } from './AdminLists';
import './admin.css';

const initialAccounts = { search: '', role_filter: 'all', status_filter: 'all' };
const initialLog = { search_query: '', source_filter: 'all', status_filter: 'all' };
const number = value => value == null ? '—' : formatNumber(value);

function WorkQueue({ warehouse }) {
  const { required, ready } = warehouse.data || {};
  const known = Number.isInteger(required) && Number.isInteger(ready) && required >= ready && ready >= 0;
  const missing = known && required > ready;
  const Icon = missing ? AlertCircle : known && required ? CheckCircle2 : Database;
  return <section className={'panel work-queue' + (missing ? ' needs-sync' : '')}>
    <Icon size={20} aria-hidden="true" />
    <div>
      <h2>Việc cần xử lý</h2>
      <LoadState state={warehouse} name="tình trạng kho" />
      {warehouse.data && <p>{!known ? 'Chưa xác định được độ phủ embedding.'
        : !required ? 'Kho chưa có đoạn cần lập chỉ mục.'
        : missing ? <>Còn <b>{number(required - ready)} đoạn</b> chưa có embedding. Đồng bộ để bổ sung chỉ mục đối chiếu.</>
        : 'Đã đủ embedding cho tất cả các đoạn cần lập chỉ mục.'}</p>}
    </div>
    {known && <Link className="button" to="/quan-ly-kho" state={missing ? { openSync: true } : null}>
      {missing ? 'Mở đồng bộ' : 'Mở kho'} <ArrowRight size={15} aria-hidden="true" />
    </Link>}
  </section>;
}

function Indicators({ overview, warehouse }) {
  const s = overview.data;
  const stats = warehouse.data?.stats;
  const durationHint = !s?.total_checks ? 'Chưa có lượt kiểm tra'
    : s.avg_latency_ms === 0 ? 'API trả 0 nếu thiếu thời gian' : 'Lượt có thời gian xử lý';
  return <>
    <LoadState state={overview} name="chỉ số quản trị" />
    {s && <Metrics icons={[Users, FileCheck, Database, Timer].map(Icon => <Icon size={16} strokeWidth={1.75} aria-hidden="true" />)} items={[
      ['Tài khoản', number(s.total_users), number(s.active_users) + ' hoạt động · ' + number(s.admin_users) + ' quản trị'],
      ['Lượt kiểm tra', number(s.total_checks), number(s.success_checks) + ' hoàn thành · ' + number(s.failed_checks) + ' thất bại'],
      ['Tài liệu tham chiếu', number(s.total_docs), number(s.active_docs) + ' kích hoạt · ' + number(stats?.total_versions) + ' phiên bản'],
      ['Xử lý trung bình', s.total_checks && s.avg_latency_ms != null ? number(s.avg_latency_ms) + ' ms' : '—',
        durationHint],
    ]} />}
  </>;
}

function Operations({ warehouse, stats }) {
  const [open, setOpen] = useState(false);
  const refs = useAdminData(open ? '/admin/references?limit=5' : null);
  return <Panel title="Thông tin vận hành">
    <div className="ops-info">
      <span>Đoạn có embedding <b>{number(warehouse?.ready)} / {number(warehouse?.required)}</b></span>
      <span>Tỷ lệ tương đồng trung bình <b>{stats?.success_checks ? number(stats.avg_overlap) + '%' : '—'}</b></span>
      <button className="button text-button" aria-expanded={open} onClick={() => setOpen(!open)}>Tài liệu cập nhật gần đây</button>
    </div>
    {open && <>
      <LoadState state={refs} name="tài liệu gần đây" />
      {refs.data && <Table rows={refs.data} columns={[
        ['Tài liệu', 'tieu_de'], ['Nguồn', 'loai_nguon'],
        ['Cập nhật', row => formatCheckTime({ ngay_tao: row.ngay_cap_nhat })],
        ['Trạng thái', row => row.dang_hoat_dong ? 'Kích hoạt' : 'Ngừng sử dụng'],
      ]} empty="Kho tài liệu tham chiếu hiện đang trống." />}
    </>}
  </Panel>;
}

export function Admin({ account }) {
  const [tab, setTab] = useState(0);
  const [accounts, setAccounts] = useState(initialAccounts);
  const [log, setLog] = useState(initialLog);
  const overview = useAdminData('/admin/overview');
  const warehouse = useAdminData('/admin/references/overview');
  // Share the unfiltered sample between overview and monitoring.
  const sample = useAdminData('/admin/checks?limit=200');
  const filtered = log.search_query || log.source_filter !== 'all' || log.status_filter !== 'all';
  const panel = useRef(null);
  const jumped = useRef(false);
  function monitor() {
    jumped.current = true;
    setLog(initialLog);
    setTab(2);
  }
  useEffect(() => {
    if (jumped.current) {
      jumped.current = false;
      panel.current.querySelector('[aria-selected=true]').focus();
      panel.current.scrollIntoView({ block: 'start' });
    }
  }, [tab]);

  return <div className="admin-console" ref={panel}>
    <h1>Quản trị hệ thống</h1>
    {tab === 0 && <WorkQueue warehouse={warehouse} />}
    {tab === 0 && <Indicators overview={overview} warehouse={warehouse} />}
    <Tabs name="Quản trị" labels={['Tổng quan', 'Tài khoản', 'Giám sát']} active={tab} change={setTab}>
      {tab === 0 && <>
        <LoadState state={sample} name="hoạt động kiểm tra" />
        {sample.data && <>
          <ActivityChart rows={sample.data} receivedAt={sample.receivedAt} />
          <Panel className="recent-checks">
            <div className="ops-heading"><h2>Phiên kiểm tra gần đây</h2>
              <button className="button" onClick={monitor}>Xem giám sát <ArrowRight size={15} aria-hidden="true" /></button>
            </div>
            <CheckLog rows={sample.data.slice(0, 5)} />
          </Panel>
        </>}
        <Operations warehouse={warehouse.data} stats={overview.data} />
      </>}
      {tab === 1 && <AccountManagement account={account} filters={accounts} apply={setAccounts}
        reset={initialAccounts} changed={overview.retry} />}
      {tab === 2 && <Audit filters={log} apply={setLog} reset={initialLog} sample={sample}
        path={filtered ? '/admin/checks' + query({ ...log, limit: 200 }) : null} />}
    </Tabs>
  </div>;
}
