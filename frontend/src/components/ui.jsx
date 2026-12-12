import { useId } from 'react';
import { AlertCircle, CheckCircle2, LoaderCircle } from 'lucide-react';

export function Notice({ children, tone = 'info' }) {
  if (!children) return null;
  return <div className={`notice ${tone}`} role={tone === 'error' ? 'alert' : 'status'}>
    {tone === 'error' ? <AlertCircle size={18} /> : tone === 'success' ? <CheckCircle2 size={18} /> : null}
    <div>{children}</div>
  </div>;
}

export function Feedback({ state, loading = 'Đang tải dữ liệu…' }) {
  return <>
    {(state.loading || state.busy) && <div className="loading" role="status"><LoaderCircle size={17} />{loading}</div>}
    <Notice tone="error">{state.error?.message}</Notice>
    <Notice tone="success">{state.message}</Notice>
  </>;
}

export function Page({ title, description, children, actions }) {
  return <><header className="page-heading">
    <div><h1>{title}</h1>{description && <p>{description}</p>}</div>
    {actions && <div className="actions">{actions}</div>}
  </header>{children}</>;
}

export function Panel({ title, children, className = '' }) {
  return <section className={`panel ${className}`}>{title && <h2>{title}</h2>}{children}</section>;
}

export function Metrics({ items, icons = [] }) {
  return <div className="metrics">{items.map(([label, value, detail], i) => <div className="metric" key={label}>
    <span>{icons[i]}{label}</span><strong>{value}</strong>{detail && <small>{detail}</small>}
  </div>)}</div>;
}

export function Tabs({ labels, active, change, children, name, shortLabels }) {
  const id = useId();
  function navigate(event) {
    const next = {
      ArrowLeft: (active + labels.length - 1) % labels.length,
      ArrowRight: (active + 1) % labels.length,
      Home: 0,
      End: labels.length - 1,
    }[event.key];
    if (next == null) return;
    event.preventDefault();
    event.currentTarget.children[next].focus();
    change(next);
  }
  return <>
    <div role="tablist" className="tabs" aria-label={name} onKeyDown={navigate}>
      {labels.map((label, index) =>
        <button key={label} type="button" role="tab" id={id + index} aria-controls={id + '-panel'}
          aria-selected={active === index} tabIndex={active === index ? 0 : -1}
          aria-label={shortLabels ? label : undefined} onClick={() => change(index)}>
          {shortLabels ? <><span className="tab-full">{label}</span><span className="tab-short">{shortLabels[index]}</span></> : label}
        </button>)}
    </div>
    <div role="tabpanel" id={id + '-panel'} aria-labelledby={id + active} tabIndex={0}>{children}</div>
  </>;
}

export function Field({ label, children }) {
  return <label className="field"><span>{label}</span>{children}</label>;
}

export function Pagination({ page, setPage, hasNext, loading }) {
  if (!page && !hasNext) return null;
  return <nav className="actions pad-top" aria-label="Phân trang">
    <button type="button" className="button" disabled={!page || loading}
      onClick={() => setPage(page - 1)}>Trang trước</button>
    <span>Trang {page + 1}</span>
    <button type="button" className="button" disabled={!hasNext || loading}
      onClick={() => setPage(page + 1)}>Trang sau</button>
  </nav>;
}

export function Select({ label, value, onChange, options }) {
  return <Field label={label}><select value={value} onChange={event => onChange(event.target.value)}>
    {options.map(option => {
      const [key, name] = Array.isArray(option) ? option : [option, option];
      return <option value={key} key={key}>{name}</option>;
    })}
  </select></Field>;
}

export function Table({ columns, rows, empty = 'Chưa có dữ liệu phù hợp.' }) {
  if (!rows.length) return <Notice>{empty}</Notice>;
  return <div className="table-wrap"><table>
    <thead><tr>{columns.map(([label]) => <th scope="col" key={label}>{label}</th>)}</tr></thead>
    <tbody>{rows.map((row, index) => <tr key={index}>{columns.map(([label, value]) =>
      <td key={label}>{(typeof value === 'function' ? value(row) : row[value]) ?? '—'}</td>)}</tr>)}</tbody>
  </table></div>;
}

export function FilePreview({ preview, children }) {
  return <>
    {children ?? <Field label="Chọn tệp văn bản (.txt hoặc .docx)">
      <input type="file" accept=".txt,.docx" onChange={event => preview.setFile(event.target.files[0] || null)} />
    </Field>}
    <Feedback state={preview} loading="Đang đọc tệp…" />
    {preview.data && <>
      <Notice tone="success">Đã đọc tệp {preview.data.filename} thành công.</Notice>
      <details open><summary>Xem trước nội dung trích xuất từ tệp</summary>
        <pre className="document compact">{preview.data.text}</pre>
      </details>
    </>}
  </>;
}

