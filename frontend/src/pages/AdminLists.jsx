import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { api, query } from '../services/api';
import { Feedback, Field, Notice, Pagination, Panel, Select } from '../components/ui';
import { useData } from '../hooks/requests';
import { formatCheckTime, formatNumber, formatPercent, inputType, sourceOptions, statuses } from '../utils/format';
import ActivityChart from './ActivityChart';

const roles = { user: 'Người dùng', admin: 'Quản trị viên' };
const states = { active: 'Hoạt động', disabled: 'Vô hiệu hóa' };
const all = ['all', 'Tất cả'];
const pageSize = 12;
function latency(row) {
  const ms = row.thoi_gian_xu_ly_ms;
  if (ms == null || (ms === 0 && row.trang_thai !== 'success')) return '—';
  return formatNumber(ms) + ' ms';
}

const when = value => formatCheckTime({ ngay_tao: value });

export function useAdminData(path) {
  const [revision, refresh] = useState(0);
  return { ...useData(path, revision), retry: () => refresh(n => n + 1) };
}

export function LoadState({ state, name }) {
  return <>
    <Feedback state={state} loading={'Đang tải ' + name + '…'} />
    {state.error && <button className="button" onClick={state.retry}>Thử lại {name}</button>}
  </>;
}

function Filters({ filters, apply, reset, accounts = false }) {
  const key = accounts ? 'search' : 'search_query';
  const [text, setText] = useState(filters[key]);
  useEffect(() => {
    if (text.trim() === filters[key]) return;
    const timer = setTimeout(() => apply({ ...filters, [key]: text.trim() }), 350);
    return () => clearTimeout(timer);
  }, [text, filters, key, apply]);
  function change(field, value) {
    apply({ ...filters, [key]: text.trim(), [field]: value });
  }
  return <div className="ops-filters" role="search">
    <Field label={accounts ? 'Tìm kiếm tài khoản' : 'Tìm kiếm phiên kiểm tra'}>
      <input type="search" placeholder={accounts ? 'Tên hoặc email' : 'Mã lượt, người dùng, tệp'}
        value={text} onChange={e => setText(e.target.value)} />
    </Field>
    {accounts
      ? <Select label="Vai trò" options={[all, ...Object.entries(roles)]} value={filters.role_filter}
        onChange={value => change('role_filter', value)} />
      : <Select label="Nguồn đầu vào" options={sourceOptions} value={filters.source_filter}
        onChange={value => change('source_filter', value)} />}
    <Select label={accounts ? 'Trạng thái' : 'Trạng thái xử lý'} options={[all, ...Object.entries(accounts ? states : statuses)]}
      value={filters.status_filter} onChange={value => change('status_filter', value)} />
    <button className="button" onClick={() => { setText(''); apply(reset); }}>Xóa bộ lọc</button>
  </div>;
}

function Badge({ value }) {
  return <span className={'ops-badge ' + value}>{statuses[value] || states[value] || 'Không rõ'}</span>;
}

function PagedTable({ rows, columns, caption, identify, render }) {
  const [page, setPage] = useState(0);
  const start = page * pageSize;
  const table = useRef(null);
  function change(next) {
    setPage(next);
    table.current.focus();
    table.current.scrollIntoView({ block: 'start' });
  }
  return <div className="ops-list" tabIndex={-1} ref={table}>
    <table aria-label={caption}>
      <thead><tr>{columns.map(label => <th key={label} scope="col">{label}</th>)}</tr></thead>
      <tbody>{rows.slice(start, start + pageSize).map(row => <tr key={row[identify]}>
        {render(row).map((value, i) => <td key={columns[i]} data-label={columns[i]}>{value}</td>)}
      </tr>)}</tbody>
    </table>
    <Pagination page={page} setPage={change} hasNext={start + pageSize < rows.length} />
  </div>;
}

export function CheckLog({ rows, filtered }) {
  if (!rows.length) return <p role="status">{filtered ? 'Không có lượt kiểm tra phù hợp.' : 'Chưa có phiên kiểm tra nào được ghi nhận.'}</p>;
  return <PagedTable rows={rows} identify="ma_lan_kiem_tra" caption="Các lượt kiểm tra"
    columns={['Mã lượt', 'Người dùng', 'Thời gian', 'Nguồn', 'Trạng thái', 'Tương đồng', 'Xử lý']}
    render={row => [
      <b>#{row.ma_lan_kiem_tra}</b>,
      <div>{row.ten_hien_thi || '—'}<small>{row.ten_dang_nhap}</small></div>,
      <span className="ops-date">{when(row.thoi_gian)}</span>,
      <div>{inputType(row)}{row.ten_tap_tin_dau_vao && <small>{row.ten_tap_tin_dau_vao}</small>}</div>,
      <Badge value={row.trang_thai} />,
      <span className="ops-num">{row.trang_thai === 'success' ? formatPercent(row.diem_tong_the) : '—'}</span>,
      <span className="ops-num">{latency(row)}</span>,
    ]} />;
}

export function Audit({ path, sample, ...props }) {
  const matches = useAdminData(path);
  const state = path ? matches : sample;
  return <>
    <Panel className="ops-audit">
      <div className="ops-heading">
        <div><h2>Nhật ký kiểm tra</h2>
          <p className="muted">Tối đa 200 lượt gần nhất phù hợp, theo mã giảm dần.</p></div>
        <button className="button" onClick={state.retry} disabled={state.loading}>Làm mới</button>
      </div>
      <Filters {...props} />
      <LoadState state={state} name="nhật ký" />
      {state.data && <>
        <p className="ops-count">{state.data.length} lượt trong mẫu · 12 lượt mỗi trang</p>
        <CheckLog rows={state.data} filtered={!!path} />
      </>}
    </Panel>
    {state.data?.length > 0 && <ActivityChart rows={state.data} />}
  </>;
}

function ConfirmChange({ action, close, done }) {
  const { target, field, value } = action;
  const id = target.ma_nguoi_dung;
  const role = field === 'role';
  const current = role ? roles[target.vai_tro] : states[target.trang_thai];
  const next = role ? roles[value] : states[value];
  const impact = {
    disabled: 'Các phiên đăng nhập sẽ bị thu hồi. Tài khoản không thể đăng nhập cho đến khi được kích hoạt lại.',
    active: 'Tài khoản có thể đăng nhập lại với vai trò hiện tại.',
    admin: 'Tài khoản sẽ có quyền quản lý người dùng, kho tài liệu và xem nhật ký toàn hệ thống.',
    user: 'Tài khoản sẽ mất quyền truy cập các chức năng quản trị.',
  };
  const modal = useRef(null);
  const pending = useRef(null);
  const [state, setState] = useState({});
  useLayoutEffect(() => {
    const dialog = modal.current;
    dialog.showModal();
    return () => { pending.current?.abort(); dialog.close(); };
  }, []);
  function cancel() {
    if (!pending.current) close();
  }
  async function confirm() {
    if (pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    setState({ busy: true });
    try {
      await api('/admin/users/' + id + '/' + field, {
        method: 'PATCH', body: { [field]: value }, signal: controller.signal,
      });
      if (!controller.signal.aborted) done();
    } catch (error) {
      if (!controller.signal.aborted) {
        pending.current = null;
        setState({ error });
      }
    }
  }
  return <dialog ref={modal} className="ops-confirm" aria-labelledby="change-title" aria-describedby="change-body"
    onCancel={event => { event.preventDefault(); cancel(); }}
    onKeyDown={event => {
      if (event.key !== 'Tab') return;
      event.preventDefault();
      const [safe, accept] = modal.current.querySelectorAll('button');
      (document.activeElement === safe ? accept : safe).focus();
    }}>
    <h2 id="change-title">{role ? 'Thay đổi vai trò' : value === 'active' ? 'Kích hoạt tài khoản' : 'Vô hiệu hóa tài khoản'}?</h2>
    <div id="change-body">
      <strong>{target.ten_hien_thi} · #{id}</strong>
      <p>{target.ten_dang_nhap}</p>
      <p className="ops-transition">{current} → <b>{next}</b></p>
      <p>{impact[value]}</p>
    </div>
    <Feedback state={state} loading="Đang lưu thay đổi…" />
    <div className="actions">
      <button className="button" aria-disabled={state.busy} onClick={cancel}>Hủy</button>
      <button className={'button ' + (value === 'disabled' ? 'danger' : 'primary')} aria-disabled={state.busy}
        onClick={confirm}>{state.error ? 'Thử lại' : 'Xác nhận'}</button>
    </div>
  </dialog>;
}

export function AccountManagement({ account, filters, apply, reset, changed }) {
  const [action, setAction] = useState(null);
  const [message, setMessage] = useState('');
  const heading = useRef(null);
  const state = useAdminData('/admin/users' + query(filters));
  function done() {
    const detail = action.field === 'role' ? 'vai trò' : 'trạng thái';
    setMessage('Đã cập nhật ' + detail + ' tài khoản #' + action.target.ma_nguoi_dung + '.');
    setAction(null);
    state.retry();
    changed();
    requestAnimationFrame(() => heading.current?.focus());
  }
  function controls(target) {
    if (target.ma_nguoi_dung === account.ma_nguoi_dung) return <small>Tài khoản của bạn · Được bảo vệ</small>;
    const active = target.trang_thai === 'active';
    return <div className="actions">
      <button className="button" onClick={() => setAction({ target, field: 'role', value: target.vai_tro === 'user' ? 'admin' : 'user' })}>
        Đổi vai trò<span className="sr-only"> cho {target.ten_dang_nhap}</span>
      </button>
      <button className={active ? 'button danger' : 'button'}
        onClick={() => setAction({ target, field: 'status', value: active ? 'disabled' : 'active' })}>
        {active ? 'Vô hiệu hóa' : 'Kích hoạt'}<span className="sr-only"> {target.ten_dang_nhap}</span>
      </button>
    </div>;
  }
  return <Panel className="ops-accounts">
    <h2 tabIndex={-1} ref={heading}>Quản lý tài khoản</h2>
    <Filters {...{ filters, apply, reset }} accounts />
    <Notice tone="success">{message}</Notice>
    <LoadState state={state} name="danh sách tài khoản" />
    {state.data && (state.data.length ? <>
      <p className="ops-count">{formatNumber(state.data.length)} tài khoản · 12 tài khoản mỗi trang</p>
      <PagedTable rows={state.data} identify="ma_nguoi_dung" caption="Tài khoản và quyền truy cập"
        columns={['Tài khoản', 'Vai trò', 'Trạng thái', 'Hoạt động', 'Thao tác']}
        render={row => [
          <div><b>{row.ten_hien_thi}</b> · #{row.ma_nguoi_dung}<small>{row.ten_dang_nhap}</small><small>{row.email || '—'}</small></div>,
          roles[row.vai_tro], <Badge value={row.trang_thai} />,
          <div>{formatNumber(row.so_luot_kiem_tra)} lượt · TB {row.so_luot_kiem_tra ? formatPercent(row.diem_tb) : '—'}
            <small>{row.lan_dang_nhap_cuoi ? 'Đăng nhập ' + when(row.lan_dang_nhap_cuoi) : 'Chưa đăng nhập'}</small></div>,
          controls(row),
        ]} />
    </> : <p role="status">Không tìm thấy tài khoản phù hợp.</p>)}
    {action && <ConfirmChange action={action} close={() => setAction(null)} done={done} />}
  </Panel>;
}
