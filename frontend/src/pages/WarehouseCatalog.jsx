import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { ArrowLeft, ChevronRight, FileText, Plus } from 'lucide-react';
import { Feedback, Field, Notice, Pagination, Panel, Select, Tabs } from '../components/ui';
import { useData } from '../hooks/requests';
import { displayTitle, referenceSources } from '../utils/format';
import { api } from '../services/api';
import { Load, Slice, date, references, source, status, useDirectory, useOperation, validId, versionName } from './warehouseShared';

const filters = { search: '', status: 'all', source_filter: 'all' };
const statuses = [['all', 'Tất cả'], ['active', 'Đang dùng'], ['inactive', 'Ngừng sử dụng']];
const narrow = () => matchMedia('(max-width: 1100px)').matches;

function Badge({ active }) {
  return <span className={'wh-tag ' + (active ? 'ok' : '')}>{status(active)}</span>;
}

export function Catalog({ revision, refresh, selection, select, create, show, message, announce }) {
  const list = useDirectory(references, filters, revision, 'search');
  const id = selection?.id;
  const detail = useData(validId(id) ? references + '/' + id : null, revision);
  const doc = detail.data?.ma_tai_lieu === id ? detail.data : null;
  const pane = useRef(null);
  const origin = useRef(null);
  const scroll = useRef(0);
  const restore = useRef(false);
  const { draft } = list;
  const filtered = Object.keys(filters).some(k => filters[k] !== draft[k]);
  function clear() { select(null); announce(''); }
  function change(key, value) { clear(); list.change(key, value); }
  function back() {
    clear();
    requestAnimationFrame(() => {
      const from = origin.current;
      (from?.isConnected ? from : document.querySelector('.wh-list input'))?.focus({ preventScroll: true });
      if (from?.isConnected) window.scrollTo(0, scroll.current);
    });
  }
  useLayoutEffect(() => {
    if (!id || !narrow()) return;
    pane.current.focus({ preventScroll: true });
    pane.current.scrollIntoView({ block: 'start' });
  }, [id, !!doc]);
  useLayoutEffect(() => {
    if (!restore.current || detail.loading || list.loading) return;
    restore.current = false;
    const control = pane.current?.querySelector('.wh-status');
    (control || document.querySelector('.wh-list input'))?.focus();
  }, [detail.loading, list.loading]);
  useEffect(() => {
    if (id && !selection.external && list.data && !list.rows.some(row => row.ma_tai_lieu === id)) {
      select(null);
      announce('Tài liệu không còn trên trang này. Danh mục đã được cập nhật.');
    }
  }, [id, selection, list.data, list.rows, select, announce]);
  return <>
    <Notice>{message}</Notice>
    <div className={'wh-catalog' + (id ? ' has-doc' : '')}>
      <Panel className="wh-list wh-stack">
        <div className="wh-title"><h2>Danh mục tài liệu</h2>
          <button className="button" onClick={() => show('add')}><Plus size={16} aria-hidden="true" /> Thêm</button></div>
        <Field label="Tìm kiếm tài liệu"><input type="search" value={draft.search} placeholder="Nhập tiêu đề…"
          onChange={e => change('search', e.target.value)} /></Field>
        <div className="wh-pair">
          <Select label="Trạng thái" value={draft.status} onChange={v => change('status', v)} options={statuses} />
          <Select label="Loại nguồn" value={draft.source_filter} onChange={v => change('source_filter', v)} options={referenceSources} />
        </div>
        {filtered && <div><button className="wh-link" onClick={() => { clear(); list.reset(); }}>Xóa bộ lọc</button></div>}
        {list.pending ? <p role="status">Đang tìm…</p> : <>
          <Load state={list} retry={list.reload} />
          {list.data && !list.rows.length && <Notice>{filtered ? 'Không tìm thấy tài liệu phù hợp.' : 'Kho chưa có tài liệu.'}</Notice>}
          <div className="wh-items">{list.rows.map(row => {
            const key = row.ma_tai_lieu;
            return <button className="wh-row" key={key} aria-pressed={id === key} onClick={e => {
              origin.current = e.currentTarget;
              scroll.current = window.scrollY;
              announce('');
              select({ id: key });
            }}>
              <span><b>{row.tieu_de || 'Tài liệu #' + key}</b>
                <small>#{key} · {source(row.loai_nguon)} · {row.so_phien_ban_hien_tai ? 'v' + row.so_phien_ban_hien_tai : 'Chưa có phiên bản'}</small>
                <small>{date(row.cap_nhat_gan_nhat || row.ngay_cap_nhat || row.ngay_tao)}</small></span>
              <span><Badge active={row.dang_hoat_dong} />{id === key && <small>Đang xem</small>}</span>
              <ChevronRight size={16} aria-hidden="true" />
            </button>;
          })}</div>
          <Pagination {...list.pagination} setPage={n => { clear(); list.pagination.setPage(n); }} />
        </>}
      </Panel>
      <section className="panel wh-pane wh-stack" tabIndex={-1} aria-label="Chi tiết tài liệu" ref={pane}>
        {!id ? <div className="wh-empty"><FileText size={32} aria-hidden="true" />
          <h2>Chi tiết tài liệu</h2><p>Chọn một tài liệu để đọc nội dung, xem phiên bản và kiểm tra embedding.</p></div>
          : <>
            <div className="actions"><button className="wh-link wh-back" onClick={back}><ArrowLeft size={16} /> Danh mục</button>
              <small>Tài liệu #{id}</small></div>
            <Load state={detail} retry={refresh} />
            {detail.error?.status === 404 && <Notice>Tài liệu không còn tồn tại.</Notice>}
            {detail.data && !doc && <Notice tone="error">Mã tài liệu không khớp. Hãy làm mới kho.</Notice>}
            {doc && <Detail doc={doc} selection={selection} create={create} select={select}
              changed={() => {
                restore.current = true;
                announce((doc.dang_hoat_dong ? 'Đã ngừng sử dụng' : 'Đã kích hoạt') + ' tài liệu #' + id + '.');
                refresh();
                if (draft.status !== 'all') select(null);
              }} />}
          </>}
      </section>
    </div>
  </>;
}

function Detail({ doc, selection, create, select, changed }) {
  const [confirm, setConfirm] = useState(false);
  const latest = doc.latest_version;
  const version = selection.version == null ? latest : doc.versions.find(v => v.so_phien_ban === selection.version);
  return <>
    <div className="wh-title"><h2>{doc.tieu_de}</h2><Badge active={doc.dang_hoat_dong} /></div>
    {doc.mo_ta && <p>{doc.mo_ta}</p>}
    <small>Tạo {date(doc.ngay_tao)} · Cập nhật {date(doc.ngay_cap_nhat)} · {doc.versions.length} phiên bản</small>
    <div className="wh-pair wh-meta">
      <span>Hiện hành<b>{versionName(latest)}</b></span><span>Mới nhất<b>{versionName(latest)}</b></span>
    </div>
    <div className="actions">
      <button className="button" onClick={() => create(doc)}>Tạo phiên bản mới</button>
      <button className={'button wh-status' + (doc.dang_hoat_dong ? ' danger' : '')} onClick={() => setConfirm(true)}>
        {doc.dang_hoat_dong ? 'Ngừng sử dụng tài liệu' : 'Kích hoạt tài liệu'}</button>
    </div>
    {confirm && <StatusDialog doc={doc} close={() => setConfirm(false)} changed={changed} />}
    {doc.versions.length > 0 && <Select label="Phiên bản đang xem" value={version?.so_phien_ban ?? ''}
      options={[...(!version ? [['', 'Chọn phiên bản']] : []), ...doc.versions.map(v => [v.so_phien_ban,
        versionName(v) + (v.so_phien_ban === latest?.so_phien_ban ? ' · Mới nhất' : ' · Lưu trữ')])]}
      onChange={value => select({ ...selection, version: Number(value) })} />}
    {version ? <Version key={version.ma_phien_ban_tai_lieu} version={version} />
      : <Notice>Không tìm thấy phiên bản để hiển thị.</Notice>}
  </>;
}

function Version({ version: v }) {
  const [mode, setMode] = useState(0);
  return <>
    <small>{source(v.loai_nguon)} {v.ten_tap_tin_nguon} · {v.nguoi_tao} · {date(v.ngay_tao)}</small>
    {v.ghi_chu_thay_doi && <p>{v.ghi_chu_thay_doi}</p>}
    {(!v.is_valid || v.validation_issues.length > 0) && <Notice tone="warning">
      <b>Cần kiểm tra phiên bản</b>{v.validation_issues.map(issue => <p key={issue}>{issue}</p>)}</Notice>}
    <Tabs name="Xem phiên bản" labels={['Văn bản', 'Đoạn (' + v.segments.length + ')']} active={mode} change={setMode}>
      {!mode ? <div className="wh-text" tabIndex={0}>{v.van_ban_goc}</div> :
        v.segments.length ? <Slice rows={v.segments}>{rows => rows.map(s =>
          <details key={s.ma_doan} className="wh-segment">
            <summary>Đoạn {s.thu_tu_doan + 1} · #{s.ma_doan} <span className={'wh-tag ' + (s.has_vector ? 'ok' : 'warn')}>
              {s.has_vector ? 'Có embedding' : 'Thiếu embedding'}</span></summary>
            <p>{s.noi_dung_goc}</p><small>{s.loai_phan_doan} · Vị trí [{s.vi_tri_bat_dau}, {s.vi_tri_ket_thuc}) · {Array.from(s.noi_dung_chuan_hoa).length} ký tự chuẩn hóa</small>
          </details>)}</Slice> : <Notice>Phiên bản chưa có đoạn.</Notice>}
    </Tabs>
    {v.hash_noi_dung && <details><summary>Mã SHA-256</summary><small>{v.hash_noi_dung}</small></details>}
  </>;
}

function StatusDialog({ doc, close, changed }) {
  const modal = useRef(null);
  const action = useOperation();
  const active = doc.dang_hoat_dong;
  useLayoutEffect(() => {
    const node = modal.current;
    node.showModal();
    return () => node.close();
  }, []);
  return <dialog className="ops-confirm" ref={modal} aria-labelledby="wh-question" aria-describedby="wh-impact"
    onCancel={e => { e.preventDefault(); if (!action.busy) close(); }}
    onKeyDown={e => {
      if (e.key !== 'Tab') return;
      e.preventDefault();
      const [cancel, confirm] = modal.current.querySelectorAll('button');
      (document.activeElement === cancel ? confirm : cancel).focus();
    }}>
    <h2 id="wh-question">{active ? 'Ngừng sử dụng' : 'Kích hoạt'} tài liệu?</h2>
    <div id="wh-impact"><strong>#{doc.ma_tai_lieu} · {doc.tieu_de}</strong>
      <p className="ops-transition">{status(active)} → <b>{status(!active)}</b></p>
      <p>{active ? 'Toàn bộ tài liệu sẽ ngừng được dùng trong các lượt đối chiếu mới. Các phiên bản vẫn được lưu.'
        : 'Phiên bản mới nhất sẽ được dùng để đối chiếu. Hệ thống sẽ tạo embedding còn thiếu nếu cần.'}</p>
    </div>
    <Feedback state={action} loading="Đang lưu thay đổi…" />
    <div className="actions">
      <button className="button" aria-disabled={action.busy} onClick={() => !action.busy && close()}>Hủy</button>
      <button className={'button ' + (active ? 'danger' : 'primary')} aria-disabled={action.busy}
        onClick={() => action.run(async signal => {
          await api(references + '/' + doc.ma_tai_lieu + '/status', { method: 'PATCH', body: { active: !active }, signal });
          if (!signal.aborted) changed();
        })}>Xác nhận</button>
    </div>
  </dialog>;
}

const historyFilters = { source: 'all', creator: '', start_date: '', end_date: '' };
const invalidDates = f => f.end_date && f.start_date > f.end_date ? 'Ngày kết thúc phải từ ngày bắt đầu trở đi.' : '';

export function VersionHistory({ revision, open }) {
  const list = useDirectory('/admin/reference-versions', historyFilters, revision, 'creator', invalidDates);
  const { draft, change } = list;
  return <Panel className="wh-stack" title="Lịch sử phiên bản">
    <div className="wh-grid">
      <Select label="Loại nguồn phiên bản" value={draft.source} onChange={v => change('source', v)} options={referenceSources} />
      <Field label="Người tạo phiên bản"><input type="search" value={draft.creator} onChange={e => change('creator', e.target.value)} /></Field>
      <Field label="Từ ngày"><input type="date" value={draft.start_date} onChange={e => change('start_date', e.target.value)} /></Field>
      <Field label="Đến ngày"><input type="date" value={draft.end_date} onChange={e => change('end_date', e.target.value)} /></Field>
    </div>
    <div><button className="wh-link" onClick={list.reset}>Xóa bộ lọc</button></div>
    {list.errorText ? <Notice tone="error">{list.errorText}</Notice> : list.pending ? <p role="status">Đang lọc…</p> : <>
      <Load state={list} retry={list.reload} />
      {list.data && !list.rows.length && <Notice>Không có phiên bản phù hợp.</Notice>}
      <div>{list.rows.map(r => <div key={r.ma_tai_lieu + '-' + r.so_phien_ban} className="wh-history">
        <div><b>{displayTitle(r.tieu_de)}</b><small>#{r.ma_tai_lieu} · {source(r.loai_nguon)} {r.ten_tap_tin_nguon}</small></div>
        <div>{r.nguoi_tao}<small>{date(r.ngay_tao)}</small></div>
        <span>{r.ghi_chu_thay_doi || '—'}</span>
        <button className="button" aria-label={'Mở v' + r.so_phien_ban + ' · Tài liệu #' + r.ma_tai_lieu}
          onClick={() => open(r.ma_tai_lieu, r.so_phien_ban)}>Mở v{r.so_phien_ban}</button>
      </div>)}</div>
      <Pagination {...list.pagination} />
    </>}
  </Panel>;
}
