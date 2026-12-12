import { useEffect, useRef, useState } from 'react';
import { Feedback, Notice, Pagination } from '../components/ui';
import { useListPage } from '../hooks/requests';
import { formatCheckTime, formatNumber, referenceSources } from '../utils/format';

export const references = '/admin/references';
export const validId = value => Number.isSafeInteger(value) && value > 0;
export const source = code => referenceSources.find(([value]) => code === value)?.[1] || code || '—';
export const date = value => formatCheckTime({ ngay_tao: value });
export const status = active => active ? 'Đang dùng' : 'Ngừng sử dụng';
export const versionName = v => v ? 'v' + v.so_phien_ban + ' · #' + v.ma_phien_ban_tai_lieu : 'Chưa có';
export function ratio(done, total) {
  if (done && done / total < .0001) return '< 0,01%';
  if (done < total && done / total > .9999) return '> 99,99%';
  return formatNumber(done * 100 / total) + '%';
}

export function Load({ state, retry }) {
  return <>
    <Feedback state={state} />
    {state.error && <div className="actions"><button type="button" className="button" onClick={retry}>Thử lại</button></div>}
  </>;
}

// Synchronous guard also covers a second submit before React commits disabled.
export function useOperation() {
  const lock = useRef(null);
  const [state, set] = useState({});
  useEffect(() => () => lock.current?.abort(), []);
  async function run(operation) {
    if (lock.current) return;
    const controller = new AbortController();
    lock.current = controller;
    try {
      set({ busy: true });
      await operation(controller.signal);
      if (!controller.signal.aborted) set({});
    } catch (error) {
      if (!controller.signal.aborted) set({ error });
    } finally {
      lock.current = null;
    }
  }
  return { ...state, run, clear: () => set({}) };
}

export function useDirectory(path, defaults, revision, textKey, validate = () => '') {
  const [draft, setDraft] = useState(defaults);
  const [filters, setFilters] = useState(defaults);
  const [page, setPage] = useState(0);
  const [reload, setReload] = useState(0);
  const error = validate(draft);
  const pending = filters !== draft;
  useEffect(() => {
    if (!pending || error) return;
    const timer = setTimeout(() => { setPage(0); setFilters(draft); }, 350);
    return () => clearTimeout(timer);
  }, [draft, pending, error]);
  const list = useListPage(path, page, filters, revision + '-' + reload, 10);
  useEffect(() => {
    if (list.data && !list.data.length && page) setPage(0);
  }, [list.data, page]);
  function update(next, defer) {
    setDraft(next);
    if (!defer && !validate(next)) { setPage(0); setFilters(next); }
  }
  return {
    ...list, draft, pending, errorText: error,
    change: (key, value) => update({ ...draft, [key]: value }, key === textKey),
    reset: () => update(defaults), reload: () => setReload(n => n + 1),
    pagination: { page, setPage, loading: list.loading, hasNext: list.hasNext },
  };
}

export function Slice({ rows, children }) {
  const [index, set] = useState(0);
  const page = Math.min(index, Math.max(0, Math.ceil(rows.length / 10) - 1));
  return <>
    {children(rows.slice(page * 10, page * 10 + 10))}
    <Pagination page={page} setPage={set} hasNext={(page + 1) * 10 < rows.length} />
  </>;
}

export function Coverage({ data, open }) {
  if (!data) return null;
  const { required, ready } = data;
  return <div className="wh-stack wh-coverage">
    <div className="wh-title"><h2>Độ phủ embedding</h2><strong>{required ? ratio(ready, required) : '—'}</strong></div>
    {required ? <>
      <progress aria-label="Độ phủ embedding" value={ready} max={required} />
      <p><b>{formatNumber(ready)} / {formatNumber(required)}</b> đoạn có vector ở lần tải gần nhất · <b>{formatNumber(required - ready)}</b> còn thiếu</p>
    </> : <Notice>Chưa có đoạn đang hoạt động cần lập chỉ mục.</Notice>}
    {open && <div><button className="button" onClick={open}>Mở đồng bộ</button></div>}
  </div>;
}

export const MiB = 1024 * 1024;
export const fileSize = bytes => bytes >= MiB ? formatNumber(bytes / MiB) + ' MiB' : formatNumber(bytes) + ' byte';

export function fileError(file) {
  if (!/\.(txt|docx)$/i.test(file.name)) return 'Chỉ hỗ trợ tệp TXT hoặc DOCX.';
  if (!file.size) return 'Tệp rỗng. Hãy chọn tệp có nội dung.';
  if (file.size > 10 * MiB) return 'Tệp vượt quá 10 MiB.';
  if (Array.from(file.name).length > 255) return 'Tên tệp vượt quá 255 ký tự.';
}

export function DropFiles({ multiple, busy, choose }) {
  function change(files) {
    if (!busy && files.length) choose(Array.from(files));
  }
  return <label className="wh-drop" onDragOver={e => e.preventDefault()}
    onDrop={e => { e.preventDefault(); change(e.dataTransfer.files); }}>
    <b>{multiple ? 'Chọn các tệp TXT hoặc DOCX' : 'Chọn tệp văn bản'}</b>
    <span>Kéo thả {multiple ? 'tệp' : 'một tệp TXT hoặc DOCX'} vào đây · Tối đa 10 MiB mỗi tệp{multiple && ', 20 tệp và 25 MiB mỗi lô'}</span>
    <input type="file" accept=".txt,.docx" multiple={multiple} disabled={busy}
      onChange={e => { change(e.target.files); e.target.value = ''; }} />
  </label>;
}
