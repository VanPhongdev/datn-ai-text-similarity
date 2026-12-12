import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { ChevronDown, LogOut, Menu, PanelLeftClose, PanelLeftOpen, UserRound, X } from 'lucide-react';
import { Feedback } from '../components/ui';
import { ThemeToggle } from '../components/Theme';
import { useAction } from '../hooks/requests';
import { adminPages, userPages } from '../routes/navigation';

function AccountMenu({ account, logout }) {
  const [open, setOpen] = useState(false);
  const group = useRef(null);
  const trigger = useRef(null);
  const { pathname } = useLocation();
  useEffect(() => {
    if (!open) return;
    function dismiss(event) {
      if (!group.current.contains(event.target)) setOpen(false);
    }
    document.addEventListener('pointerdown', dismiss);
    return () => document.removeEventListener('pointerdown', dismiss);
  }, [open]);
  useEffect(() => setOpen(false), [pathname]);
  return <div className="account-menu" ref={group}
    onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false); }}
    onKeyDown={event => {
      if (event.key === 'Escape' && open) {
        setOpen(false);
        trigger.current.focus();
      }
    }}>
    <button ref={trigger} className="account-trigger" aria-expanded={open} aria-controls="account-links"
      onClick={() => setOpen(!open)}>Tài khoản <ChevronDown size={15} /></button>
    <div hidden={!open} id="account-links">
      <strong>{account.ten_hien_thi}</strong>
      <NavLink to="/tai-khoan" onClick={() => setOpen(false)}><UserRound size={16} />Hồ sơ</NavLink>
      {logout}
    </div>
  </div>;
}

function UserBar({ account, logout, selectedId }) {
  const { pathname } = useLocation();
  const nav = useRef(null);
  useLayoutEffect(() => {
    const container = nav.current;
    function reveal() {
      const link = container.querySelector('[aria-current="page"]');
      if (!link) return;
      const outer = container.getBoundingClientRect();
      const inner = link.getBoundingClientRect();
      if (inner.left < outer.left) container.scrollLeft += inner.left - outer.left;
      if (inner.right > outer.right) container.scrollLeft += inner.right - outer.right;
    }
    reveal();
    const observer = new ResizeObserver(reveal);
    observer.observe(container);
    return () => observer.disconnect();
  }, [pathname]);
  return <header className={pathname === '/ket-qua' ? 'product-bar compact' : 'product-bar'}>
    <Link className="brand" to="/trang-chu">Similarity</Link>
    <nav ref={nav} aria-label="Điều hướng chính">{userPages.map(([path, label]) =>
      <NavLink key={path} to={selectedId && ['/ket-qua', '/bao-cao'].includes(path) ? path + '?id=' + selectedId : path}>{label}</NavLink>)}</nav>
    <ThemeToggle />
    <AccountMenu account={account} logout={logout} />
  </header>;
}

function trapDrawerFocus(event) {
  if (event.key !== 'Tab') return;
  const controls = event.currentTarget.querySelectorAll('button:enabled, a[href]');
  const first = controls[0], last = controls[controls.length - 1];
  if (event.shiftKey && event.target === first) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && event.target === last) {
    event.preventDefault();
    first.focus();
  }
}

function AdminShell({ account, logout, children }) {
  const [compact, setCompact] = useState(false);
  const dialog = useRef(null);
  const trigger = useRef(null);
  const { pathname } = useLocation();
  useEffect(() => { dialog.current.close(); }, [pathname]);
  useEffect(() => {
    const desktop = matchMedia('(min-width: 861px)');
    function onResize() {
      if (desktop.matches) dialog.current.close();
    }
    desktop.addEventListener('change', onResize);
    return () => desktop.removeEventListener('change', onResize);
  }, []);
  const collapseLabel = compact ? 'Mở rộng điều hướng' : 'Thu gọn điều hướng';
  const links = <nav aria-label="Điều hướng quản trị">
    {adminPages.map(([path, label, Icon]) =>
      <NavLink key={path} to={path} title={label} onClick={() => dialog.current.close()}>
        <Icon size={19} /><span>{label}</span>
      </NavLink>)}
    {logout}
  </nav>;
  return <div className={compact ? 'admin-shell collapsed' : 'admin-shell'}>
    <aside className="sidebar">
      <div className="side-heading"><Link className="brand" to="/quan-tri">Similarity</Link>
        <button className="icon" title={collapseLabel} aria-label={collapseLabel} onClick={() => setCompact(!compact)}>
          {compact ? <PanelLeftOpen size={19} /> : <PanelLeftClose size={19} />}
        </button>
      </div>
      {links}
    </aside>
    <dialog ref={dialog} className="drawer" aria-label="Menu quản trị" onKeyDown={trapDrawerFocus}
      onClick={event => { if (event.target === dialog.current) dialog.current.close(); }}>
      <div className="sidebar">
        <div className="side-heading"><span className="brand">Similarity</span>
          <button className="icon" aria-label="Đóng menu" onClick={() => dialog.current.close()}><X /></button>
        </div>
        {links}
      </div>
    </dialog>
    <div className="workspace">
      <header className="topbar">
        <button className="icon mobile-open" ref={trigger} aria-label="Mở menu" aria-haspopup="dialog"
          onClick={() => dialog.current.showModal()}><Menu size={21} /></button>
        <span>Không gian quản trị</span>
        <Link to="/tai-khoan" className="admin-name">{account.ten_hien_thi}</Link>
        <ThemeToggle />
      </header>
      {children}
    </div>
  </div>;
}

export default function Shell({ account, onExit, children, selectedId }) {
  const action = useAction();
  const logout = <button title="Đăng xuất" disabled={action.busy} onClick={() => action.run(onExit)}>
    <LogOut size={17} /><span>Đăng xuất</span>
  </button>;
  const content = <main id="main" className="content" tabIndex={-1}>
    <Feedback state={action} loading="Đang đăng xuất…" />{children}
  </main>;
  return <>
    <a className="skip-link" href="#main">Đến nội dung chính</a>
    {account.vai_tro === 'admin'
      ? <AdminShell account={account} logout={logout}>{content}</AdminShell>
      : <><UserBar selectedId={selectedId} account={account} logout={logout} />{content}</>}
  </>;
}
