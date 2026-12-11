import { useEffect, useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { BookOpen, FileCheck2, LogOut, Menu, X } from 'lucide-react';
import { Feedback } from '../components/ui';
import { useAction } from '../hooks/requests';
import { adminPages, userPages } from '../routes/navigation';

function Brand() {
  return <div className="brand"><span className="brand-icon"><FileCheck2 size={23} /></span>
    <div><strong>Kiểm tra trùng lặp</strong><small>Hệ thống đối chiếu văn bản</small></div></div>;
}

export default function Shell({ account, onExit, children }) {
  const [menu, setMenu] = useState(false);
  const action = useAction();
  const location = useLocation();
  const pages = account.vai_tro === 'admin' ? adminPages : userPages;
  const current = pages.find(([path]) => path === location.pathname)?.[1];
  useEffect(() => setMenu(false), [location.pathname]);
  return <div className="shell">
    {menu && <button className="scrim" type="button" aria-label="Đóng điều hướng" onClick={() => setMenu(false)} />}
    <aside className={menu ? 'sidebar open' : 'sidebar'}>
      <Brand />
      <button className="mobile-close icon" aria-label="Đóng menu" onClick={() => setMenu(false)}><X size={20} /></button>
      <nav aria-label="Điều hướng chính">{pages.map(([path, label, Icon]) =>
        <NavLink key={path} to={path}><Icon size={19} />{label}</NavLink>)}</nav>
      <div className="sidebar-bottom">
        {account.vai_tro === 'admin' && <div className="sidebar-model"><BookOpen size={16} />MiniLM-L12-v2</div>}
        <div className="who"><span className="avatar">{account.ten_hien_thi.slice(0, 1).toUpperCase()}</span>
          <div><strong>{account.ten_hien_thi}</strong><small>{account.vai_tro === 'admin' ? 'Quản trị viên' : 'Người dùng'}</small></div></div>
        <button className="sign-out" disabled={action.busy} onClick={() => action.run(onExit)}><LogOut size={17} />Đăng xuất</button>
      </div>
    </aside>
    <div className="workspace">
      <header className="topbar"><button className="mobile-open icon" aria-label="Mở menu" onClick={() => setMenu(true)}><Menu size={21} /></button>
        <span>{current}</span><span className="top-role">{account.vai_tro === 'admin' ? 'Quản trị viên' : 'Người dùng'}</span>
      </header>
      <main className="content"><Feedback state={action} />{children}</main>
    </div>
  </div>;
}

