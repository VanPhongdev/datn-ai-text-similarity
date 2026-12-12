import { useLayoutEffect, useRef, useState } from 'react';
import { Download } from 'lucide-react';
import { Feedback } from '../components/ui';
import { download } from '../services/api';

// The parent keys this control by the report ID or the applied history filters.
export default function ExportActions({ files, disabled, children }) {
  const pending = useRef(null);
  const [open, setOpen] = useState(false);
  const trigger = useRef(null);
  const grouped = files.length > 1;
  const [state, setState] = useState({});
  useLayoutEffect(() => () => pending.current?.abort(), []);

  async function save(file) {
    if (disabled || pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    setState({ busy: true, file });
    try {
      const name = await download(file.path, file.name, controller.signal);
      setState({ message: 'Đã gửi tệp ' + name + ' tới trình duyệt.' });
    } catch (error) {
      if (!controller.signal.aborted) setState({ error, file });
    } finally {
      pending.current = null;
    }
  }

  return <div className="file-actions">
    <div className="actions" onKeyDown={event => {
      if (event.key === 'Escape' && open) {
        setOpen(false);
        trigger.current.focus();
      }
    }}>
      {grouped && <button ref={trigger} className="button primary export-toggle" aria-expanded={open}
        onClick={() => setOpen(!open)}><Download size={16} aria-hidden="true" />Xuất báo cáo</button>}
      <div className={grouped ? 'export-options' : 'single-export'} data-open={open}>
      {files.map(file => <button key={file.path} type="button" className="button"
        disabled={disabled || state.busy} onClick={() => save(file)} aria-label={file.label}>
        <Download size={16} aria-hidden="true" />{file.short || <><span className="tab-full">{file.label}</span><span className="tab-short">CSV</span></>}
      </button>)}
      </div>
      {children}
    </div>
    <Feedback state={state} loading={'Đang tải ' + state.file?.name + '…'} />
    {state.error && <button className="button" disabled={disabled} onClick={() => save(state.file)}>Thử tải lại</button>}
  </div>;
}
