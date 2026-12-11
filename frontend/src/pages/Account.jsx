import { Link } from 'react-router-dom';
import { ArrowRight, FileCheck2, LockKeyhole, UserRound } from 'lucide-react';
import { api } from '../services/api';
import { Feedback, Field, Metrics, Notice, Page, Panel } from '../components/ui';
import { useAction, useData } from '../hooks/requests';
import { pct } from '../utils/format';

function formFields(event) {
  event.preventDefault();
  return Object.fromEntries(new FormData(event.currentTarget));
}

export function AuthPage({ registration = false, onLogin, notice }) {
  const action = useAction();
  const title = registration ? 'Đăng ký' : 'Đăng nhập';
  return <main className="auth-layout">
    <section className="auth-intro">
      <span className="brand-icon"><FileCheck2 size={27} /></span>
      <h1>Kiểm tra trùng lặp văn bản</h1>
      <p>Đối chiếu văn bản tiếng Việt theo mức độ tương đồng từ vựng và ngữ nghĩa.</p>
    </section>
    <section className="auth-form">
      <div className="auth-card">
        <span className="page-icon">{registration ? <UserRound size={22} /> : <LockKeyhole size={22} />}</span>
        <h2>{title}</h2>
        <Notice tone="success">{notice}</Notice>
        <form className="form-grid" onSubmit={event => {
          const body = formFields(event);
          action.run(async () => {
            const result = await api(registration ? '/auth/register' : '/auth/login', { method: 'POST', body });
            if (!registration) onLogin(result);
          }, registration ? 'Tạo tài khoản thành công. Bạn có thể đăng nhập ngay bây giờ.' : undefined);
        }}>
          <Field label="Tên đăng nhập"><input name="username" autoComplete="username" required /></Field>
          {registration && <>
            <Field label="Email"><input name="email" inputMode="email" autoComplete="email" required /></Field>
            <Field label="Tên hiển thị"><input name="display_name" autoComplete="name" required /></Field>
          </>}
          <Field label="Mật khẩu"><input name="password" type="password" autoComplete={registration ? 'new-password' : 'current-password'} minLength={registration ? 8 : undefined} required /></Field>
          {registration && <Field label="Xác nhận mật khẩu"><input name="confirmation" type="password" autoComplete="new-password" required /></Field>}
          <Feedback state={action} loading={registration ? 'Đang đăng ký…' : 'Đang đăng nhập…'} />
          <button className="button primary" disabled={action.busy}>{title}<ArrowRight size={17} /></button>
        </form>
        <Link className="auth-link" to={registration ? '/dang-nhap' : '/dang-ky'}>{registration ? 'Đăng nhập' : 'Tạo tài khoản mới'}</Link>
      </div>
    </section>
  </main>;
}

export function AccountPage({ account, onAccount, onExit, onPasswordChanged }) {
  const isAdmin = account.vai_tro === 'admin';
  const records = useData(isAdmin ? null : '/checks');
  const profile = useAction(), password = useAction(), logout = useAction();
  const personal = records.data || [];
  return <Page title="Hồ sơ tài khoản" description="Quản lý thông tin cá nhân, cập nhật mật khẩu và theo dõi hoạt động kiểm tra.">
    <Metrics items={[
      ['Vai trò tài khoản', isAdmin ? 'Quản trị viên' : 'Người dùng'],
      ['Đăng nhập gần nhất', account.lan_dang_nhap_cuoi || 'Phiên hiện tại'],
      ...(!isAdmin ? [['Số lượt đã kiểm tra', personal.length], ['Tỷ lệ trùng lặp TB', personal.length ? pct(personal.reduce((sum, row) => sum + row.diem_tong_the, 0) / personal.length) : '—']] : []),
    ]} />
    <Feedback state={records} />
    <div className="split">
      <Panel title="Thông tin cá nhân">
        <form className="form-grid" onSubmit={event => {
          const body = formFields(event);
          profile.run(async () => onAccount(await api('/me', { method: 'PATCH', body })), 'Đã cập nhật hồ sơ.');
        }}>
          <Field label="Tên đăng nhập"><input disabled value={account.ten_dang_nhap} /></Field>
          <Field label="Tên hiển thị"><input name="display_name" defaultValue={account.ten_hien_thi} required /></Field>
          <Field label="Email"><input name="email" inputMode="email" defaultValue={account.email || ''} /></Field>
          <Field label="Trạng thái"><input disabled value="Đang hoạt động" /></Field>
          <Field label="Ngày tạo tài khoản"><input disabled value={account.ngay_tao} /></Field>
          <Feedback state={profile} />
          <button className="button primary" disabled={profile.busy}>Lưu thay đổi</button>
        </form>
      </Panel>
      <Panel title="Đổi mật khẩu">
        <form className="form-grid" onSubmit={event => {
          const body = formFields(event);
          password.run(async () => {
            await api('/me/password', { method: 'POST', body });
            onPasswordChanged();
          });
        }}>
          <Field label="Mật khẩu hiện tại"><input name="old_password" autoComplete="current-password" type="password" required /></Field>
          <Field label="Mật khẩu mới"><input name="new_password" autoComplete="new-password" type="password" minLength={10} required /></Field>
          <Field label="Xác nhận mật khẩu mới"><input name="confirmation" autoComplete="new-password" type="password" required /></Field>
          <Feedback state={password} />
          <button className="button primary" disabled={password.busy}>Đổi mật khẩu</button>
        </form>
      </Panel>
    </div>
    <Panel title="Phiên làm việc">
      <div className="actions">
        <button className="button danger" disabled={logout.busy} onClick={() => logout.run(onExit)}>Đăng xuất khỏi hệ thống</button>
        {isAdmin && <><Link className="button" to="/quan-ly-kho">Mở Quản lý kho</Link><Link className="button" to="/quan-tri">Mở Dashboard Admin</Link></>}
      </div>
      <Feedback state={logout} />
    </Panel>
  </Page>;
}
