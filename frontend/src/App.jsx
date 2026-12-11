import { useCallback, useEffect, useState } from 'react';
import { Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { api } from './services/api';
import { Feedback, Page } from './components/ui';
import Shell from './layouts/AppShell';
import { AccountPage, AuthPage } from './pages/Account';
import { Home, HistoryPage, Submit } from './pages/Checks';
import { Report, Results } from './pages/Results';
import { Admin, Methodology } from './pages/Admin';
import { Warehouse } from './pages/Warehouse';

export default function App() {
  const [session, setSession] = useState({ loading: true });
  const [selection, setSelection] = useState(null);
  const [draft, setDraft] = useState('');
  const navigate = useNavigate();
  const reset = useCallback((account, notice) => {
    setSelection(null);
    setDraft('');
    setSession({ account, notice });
  }, []);
  const restore = useCallback(async () => {
    setSession({ loading: true });
    try { setSession({ account: await api('/me') }); }
    catch (error) { setSession(error.status === 401 ? {} : { error }); }
  }, []);
  useEffect(() => { restore(); }, [restore]);
  useEffect(() => {
    const expire = () => reset(null);
    window.addEventListener('session-expired', expire);
    return () => window.removeEventListener('session-expired', expire);
  }, [reset]);

  const exit = async () => {
    await api('/auth/logout', { method: 'POST' });
    reset(null);
    navigate('/dang-nhap', { replace: true });
  };

  if (session.loading || session.error) {
    return <main className="standalone"><Page title="Kiểm tra trùng lặp văn bản">
      <Feedback state={session} loading="Đang khôi phục phiên…" />
      {session.error && <button className="button" onClick={restore}>Thử lại</button>}
    </Page></main>;
  }
  const account = session.account;
  if (!account) {
    return <Routes>
      <Route path="/dang-nhap" element={<AuthPage key="login" onLogin={reset} notice={session.notice} />} />
      <Route path="/dang-ky" element={<AuthPage key="register" registration />} />
      <Route path="*" element={<Navigate to="/dang-nhap" replace />} />
    </Routes>;
  }
  const isAdmin = account.vai_tro === 'admin';
  const select = (id, result) => setSelection(id == null ? null : { id, result });
  const profile = <AccountPage account={account} onAccount={updated => setSession({ account: updated })}
    onExit={exit} onPasswordChanged={() => {
      reset(null, 'Đã đổi mật khẩu thành công.');
    }} />;
  return <Shell key={account.ma_nguoi_dung} account={account} onExit={exit}>
    <Routes>
      {isAdmin ? <>
        <Route path="/quan-tri" element={<Admin account={account} />} />
        <Route path="/quan-ly-kho" element={<Warehouse />} />
        <Route path="/phuong-phap-danh-gia" element={<Methodology />} />
      </> : <>
        <Route path="/trang-chu" element={<Home select={select} />} />
        <Route path="/kiem-tra-moi" element={<Submit select={select} draft={draft} setDraft={setDraft} />} />
        <Route path="/ket-qua" element={<Results selection={selection} select={select} />} />
        <Route path="/lich-su" element={<HistoryPage selection={selection} select={select} />} />
        <Route path="/bao-cao" element={<Report selection={selection} select={select} />} />
      </>}
      <Route path="/tai-khoan" element={profile} />
      <Route path="*" element={<Navigate to={isAdmin ? '/quan-tri' : '/trang-chu'} replace />} />
    </Routes>
  </Shell>;
}

