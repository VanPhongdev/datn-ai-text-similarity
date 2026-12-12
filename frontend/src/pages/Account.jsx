import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, LogOut } from 'lucide-react';
import { api } from '../services/api';
import { Feedback, Field, Metrics, Notice, Page, Panel } from '../components/ui';
import { ThemeSettings, ThemeToggle } from '../components/Theme';
import { useAction, useData } from '../hooks/requests';
import { formatCheckTime, formatNumber, formatPercent } from '../utils/format';

function fieldError(input, body) {
  const { name, value } = input;
  const text = input.type === 'password' ? value : value.trim();
  if (input.required && !text) return 'Vui lòng điền trường này.';
  if (name === 'username' && body.confirmation != null && !/^[a-zA-Z0-9_.-]{3,32}$/.test(text)) {
    return 'Dùng 3–32 chữ cái không dấu, chữ số, dấu chấm, gạch dưới hoặc gạch nối.';
  }
  if (name === 'email' && text && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(text)) return 'Email chưa đúng định dạng.';
  if (name === 'display_name' && (Array.from(text).length < 2 || Array.from(text).length > 80)) {
    return 'Tên hiển thị cần từ 2 đến 80 ký tự.';
  }
  if (input.minLength > 0 && Array.from(text).length < input.minLength) {
    return `Mật khẩu cần ít nhất ${input.minLength} ký tự.`;
  }
  if (name === 'confirmation' && value !== (body.new_password ?? body.password)) return 'Mật khẩu xác nhận chưa khớp.';
}

function AccountForm({ children, submit, label, loading, success, primary = false }) {
  const [errors, setErrors] = useState({});
  const action = useAction();
  const submitting = useRef(false);
  async function send(event) {
    event.preventDefault();
    if (submitting.current) return;
    const form = event.currentTarget;
    const body = Object.fromEntries(new FormData(form));
    const issues = {};
    for (const field of form.querySelectorAll('input[name]')) {
      const error = fieldError(field, body);
      if (error) issues[field.name] = error;
    }
    setErrors(issues);
    const first = Object.keys(issues)[0];
    if (first) {
      form.elements.namedItem(first).focus();
      return;
    }
    // Repeated submit events can arrive before React disables the fieldset.
    submitting.current = true;
    try {
      await action.run(async () => {
        await submit(body);
        if (body.confirmation != null) form.reset();
      }, success);
    } finally {
      submitting.current = false;
    }
  }
  function input(label, name, props = {}) {
    const error = errors[name];
    return <Field label={label}>
      <input name={name} aria-label={label} required {...props} aria-invalid={Boolean(error)}
        aria-describedby={error ? name + '-error' : undefined} />
      {error && <small className="field-error" role="alert" id={name + '-error'}>{error}</small>}
    </Field>;
  }
  return <form noValidate className="form-grid" onSubmit={send} onInput={event => {
    const { name } = event.target;
    if (errors[name]) setErrors(current => ({ ...current, [name]: undefined }));
    if (action.message || action.error) action.clear();
  }}>
    <fieldset className="form-grid" disabled={action.busy}>{children(input)}</fieldset>
    <Feedback state={action} loading={loading} />
    <button className={primary ? 'button primary' : 'button'} disabled={action.busy}>
      {label}{primary && <ArrowRight size={16} />}
    </button>
  </form>;
}

export function AuthPage({ registration = false, onLogin, notice }) {
  const title = registration ? 'Đăng ký' : 'Đăng nhập';
  return <main className="auth-layout" tabIndex={-1}>
    <section className="auth-intro">
      <span className="brand">Similarity</span>
      <div>
        <div className="auth-title">Đối chiếu văn bản</div>
        <p>Kiểm tra mức độ tương đồng của văn bản tiếng Việt theo từ vựng và ngữ nghĩa.</p>
        <div className="auth-lines" aria-hidden="true"><i /><i /><i /><i /><i /></div>
      </div>
    </section>
    <section className="auth-form">
      <div className="auth-card">
        <div className="auth-header"><span className="brand">Similarity</span><ThemeToggle /></div>
        <h1>{title}</h1>
        <Notice tone="success">{notice}</Notice>
        <AccountForm primary label={title} loading={registration ? 'Đang đăng ký…' : 'Đang đăng nhập…'}
          success={registration ? 'Tạo tài khoản thành công. Bạn có thể đăng nhập ngay bây giờ.' : undefined}
          submit={async body => {
            const account = await api(registration ? '/auth/register' : '/auth/login', { method: 'POST', body });
            if (!registration) onLogin(account);
          }}>
          {input => <>
            {input('Tên đăng nhập', 'username', { autoComplete: 'username' })}
            {registration && <>
              {input('Email', 'email', { inputMode: 'email', autoComplete: 'email' })}
              {input('Tên hiển thị', 'display_name', { autoComplete: 'name' })}
            </>}
            {input('Mật khẩu', 'password', { type: 'password', autoComplete: registration ? 'new-password' : 'current-password',
              minLength: registration ? 8 : undefined, placeholder: registration ? 'Tối thiểu 8 ký tự' : undefined })}
            {registration && input('Xác nhận mật khẩu', 'confirmation', { type: 'password', autoComplete: 'new-password' })}
          </>}
        </AccountForm>
        <Link className="auth-link" to={registration ? '/dang-nhap' : '/dang-ky'}>{registration ? 'Đăng nhập' : 'Tạo tài khoản mới'}</Link>
      </div>
    </section>
  </main>;
}

export function AccountPage({ account, onAccount, onExit, onPasswordChanged }) {
  const isAdmin = account.vai_tro === 'admin';
  const records = useData(isAdmin ? null : '/checks/overview');
  const logout = useAction();
  return <Page title={isAdmin ? 'Hồ sơ quản trị' : 'Tài khoản'}>
    <Metrics items={[
      ['Vai trò', isAdmin ? 'Quản trị viên' : 'Người dùng'],
      ['Đăng nhập gần nhất', account.lan_dang_nhap_cuoi ? formatCheckTime({ ngay_tao: account.lan_dang_nhap_cuoi }) : 'Phiên hiện tại'],
      ...(!isAdmin ? [['Số lượt đã kiểm tra', records.data?.count == null ? '—' : formatNumber(records.data.count)],
        ['Tỷ lệ trùng lặp trung bình', formatPercent(records.data?.average)]] : []),
    ]} />
    <Feedback state={records} />
    <div className="split account-forms">
      <Panel title="Hồ sơ">
        <AccountForm primary label="Lưu thay đổi" loading="Đang lưu hồ sơ…" success="Đã cập nhật hồ sơ."
          submit={async body => onAccount(await api('/me', { method: 'PATCH', body }))}>
          {input => <>
            <Field label="Tên đăng nhập"><input readOnly value={account.ten_dang_nhap} /></Field>
            {input('Tên hiển thị', 'display_name', { defaultValue: account.ten_hien_thi, autoComplete: 'name' })}
            {input('Email', 'email', { defaultValue: account.email || '', inputMode: 'email', required: false, autoComplete: 'email' })}
          </>}
        </AccountForm>
      </Panel>
      <Panel title="Bảo mật">
        <AccountForm label="Đổi mật khẩu" loading="Đang đổi mật khẩu…" submit={async body => {
          await api('/me/password', { method: 'POST', body });
          onPasswordChanged();
        }}>
          {input => <>
            <input hidden readOnly autoComplete="username" value={account.ten_dang_nhap} />
            {input('Mật khẩu hiện tại', 'old_password', { type: 'password', autoComplete: 'current-password' })}
            {input('Mật khẩu mới', 'new_password', { type: 'password', autoComplete: 'new-password', minLength: 10, placeholder: 'Tối thiểu 10 ký tự' })}
            {input('Xác nhận mật khẩu mới', 'confirmation', { type: 'password', autoComplete: 'new-password' })}
          </>}
        </AccountForm>
      </Panel>
    </div>
    <Panel title="Giao diện"><ThemeSettings /></Panel>
    <div className="actions">
      <button className="button danger" disabled={logout.busy} onClick={() => logout.run(onExit)}><LogOut size={16} />Đăng xuất khỏi hệ thống</button>
      {isAdmin && <><Link className="button" to="/quan-ly-kho">Mở Quản lý kho</Link><Link className="button" to="/quan-tri">Mở Dashboard Admin</Link></>}
    </div>
    <p className="muted">Ngày tạo tài khoản · {formatCheckTime(account)} · {account.trang_thai === 'active' ? 'Đang hoạt động' : 'Đã vô hiệu hóa'}</p>
    <Feedback state={logout} loading="Đang đăng xuất…" />
  </Page>;
}
