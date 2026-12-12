import { useState } from 'react';
import { Feedback, Notice, Panel } from '../components/ui';
import { useData } from '../hooks/requests';
import { api, multipart, streamBatch } from '../services/api';
import { displayTitle } from '../utils/format';
import { Coverage, DropFiles, fileError, fileSize, Load, MiB, ratio, Slice, useOperation, validId } from './warehouseShared';

const imports = '/admin/reference-import';
const embeddings = '/admin/embeddings';
const isPending = row => validId(row?.ma_doan) && validId(row.ma_tai_lieu);

function useJob(refresh) {
  const action = useOperation();
  const [connected, setConnected] = useState(false);
  const [progress, update] = useState(null);
  const [report, setReport] = useState(null);
  function reset() { setConnected(false); update(null); setReport(null); action.clear(); }
  function start(path, body, check) {
    action.run(async signal => {
      setConnected(false); update(null); setReport(null);
      try {
        const rows = await streamBatch(path, body, update, { signal, connected: () => setConnected(true) });
        if (!check(rows) || rows.some(r => typeof r?.status !== 'string' || !r.status || typeof r.message !== 'string')) {
          throw new Error('Kết quả không khớp với yêu cầu.');
        }
        if (!signal.aborted) setReport(rows);
      } finally {
        if (!signal.aborted) refresh();
      }
    });
  }
  return { ...action, connected, start, reset, progress, report };
}

function Job({ job, sync, open, refresh }) {
  const { report, progress, error, busy, connected } = job;
  if (!busy && !error && !report) return null;
  const done = progress?.done;
  const total = progress?.total;
  const success = sync ? 'Đã đồng bộ' : 'Đã nhập';
  const ok = report?.filter(r => r.status === success).length;
  const failed = report?.filter(r => ['Lỗi đồng bộ', 'Lỗi nhập', 'Không hợp lệ'].includes(r.status)).length;
  const tone = error ? 'unknown' : !report ? 'running' : !report.length ? 'neutral'
    : ok === report.length ? 'success' : ok ? 'partial' : failed ? 'error' : 'neutral';
  return <div className="wh-stack wh-job" data-state={tone}>
    {busy && <p role="status">{!connected ? 'Đang gửi yêu cầu…' : !progress ? 'Đang chờ sự kiện đầu tiên…'
      : done === total ? 'Đang chờ kết quả cuối…' : sync ? 'Đang đồng bộ…' : 'Đang nhập tài liệu…'}</p>}
    {progress && <div className="wh-stack">
      <div className="wh-title"><b>{sync ? 'Đồng bộ' : 'Nhập lô'} · Đã xử lý {done}/{total}</b><strong>{ratio(done, total)}</strong></div>
      <progress value={done} max={total} aria-label={sync ? 'Tiến độ đồng bộ' : 'Tiến độ nhập lô'} />
    </div>}
    {error && <>
      <Notice tone="error">{error.status && error.status < 500 ? error.message : <>
        <b>Chưa xác định được kết quả đầy đủ.</b> {error.name === 'Error' && !error.cause && error.message}
        <p>Máy chủ có thể đã xử lý một số mục. Kiểm tra lại {sync ? 'danh sách còn thiếu' : 'danh mục'} trước khi gửi tiếp.</p>
      </>}</Notice>
      <div><button className="button primary" onClick={refresh}>Cập nhật trạng thái</button></div>
    </>}
    {report && (report.length ? <>
      <Notice tone={ok === report.length ? 'success' : ok ? 'warning' : 'error'}>
        <b>{ok === report.length ? 'Hoàn thành' : ok ? 'Hoàn thành một phần' : failed ? 'Xử lý không thành công' : 'Không có thay đổi'}</b>
        <p>{report.length} {sync ? 'đoạn' : 'tệp'} · {ok} thành công · {failed} lỗi · {report.length - ok - failed} khác</p>
      </Notice>
      <Slice rows={report}>{rows => <div>{rows.map((row, i) => {
        // Commit returns no structured ID. Only link an exact success receipt.
        const id = sync ? row.ma_tai_lieu : row.status === success && Number(/^Tài liệu #(\d+)$/.exec(row.message)?.[1]);
        return <div key={i} className="wh-record">
          <div><b>{sync ? 'Đoạn #' + row.ma_doan + ' · ' + displayTitle(row.tieu_de) : row.filename}</b>
            <small>{sync ? 'Tài liệu #' + id + ' ' : ''}{row.message}</small></div>
          <span className={'wh-tag ' + (row.status === success ? 'ok' : 'warn')}>{row.status}</span>
          {validId(id) && <button className="button" onClick={() => open(id)}>Mở #{id}</button>}
        </div>;
      })}</div>}</Slice>
    </> : <Notice>Không có đoạn cần xử lý khi máy chủ nhận yêu cầu. Danh sách đã được tải lại.</Notice>)}
  </div>;
}

export function BulkImport({ refresh, open, show }) {
  const [files, setFiles] = useState([]);
  const [active, setActive] = useState(true);
  const [preview, setPreview] = useState(null);
  const action = useOperation();
  const job = useJob(refresh);
  const busy = action.busy || job.busy;
  const total = files.reduce((sum, file) => sum + file.size, 0);
  const errors = files.map(fileError);
  const limit = files.length > 20 ? 'Mỗi lô tối đa 20 tệp.' : total > 25 * MiB ? 'Tổng dung lượng vượt 25 MiB.' : '';
  const ready = preview?.filter(row => row.content != null).length || 0;
  const entries = files.map(file => ['files', file]);
  const matches = rows => Array.isArray(rows) && rows.length === files.length && rows.every((r, i) => r?.filename === files[i].name);
  const finished = job.report || job.error;
  function change(next) {
    if (busy) return;
    setFiles(next); setPreview(null); action.clear(); job.reset();
  }
  function inspect() {
    action.run(async signal => {
      const rows = await api(imports + '/preview', { method: 'POST', body: multipart(entries), signal });
      if (!matches(rows)) throw new Error('Danh sách xem trước không khớp. Hãy kiểm tra lại.');
      if (!signal.aborted) setPreview(rows);
    });
  }
  return <div className="wh-stack">
    <ol className="wh-steps" aria-label="Tiến trình nhập tệp">
      {['Chọn tệp', 'Kiểm tra', 'Nhập vào kho'].map((label, i) => {
        const step = job.busy || finished ? 2 : action.busy || preview ? 1 : 0;
        const complete = i < step || (i === 2 && job.report?.length && job.report.every(r => r.status === 'Đã nhập'));
        return <li key={label} data-complete={!!complete} aria-current={i === step && !complete ? 'step' : undefined}>
          <span aria-hidden="true">{complete ? '✓' : i + 1}</span>{label}
          {complete && <span className="sr-only"> đã hoàn thành</span>}
        </li>;
      })}
    </ol>
    {!job.busy && !finished && <>
      <DropFiles multiple busy={busy} choose={change} />
      <label className="check-field"><input type="checkbox" checked={active} disabled={busy}
        onChange={e => { change(files); setActive(e.target.checked); }} />Đưa tài liệu vào đối chiếu sau khi nhập</label>
      <Notice tone="error">{limit}</Notice>
      <div className="wh-title"><b>{files.length} tệp · {fileSize(total)}</b>
        {!preview ? <button className="button primary" disabled={busy || !files.length || !!limit || errors.some(Boolean)}
          onClick={inspect}>Kiểm tra danh sách tệp</button> :
          <button className="button primary" disabled={busy || !ready} onClick={() => {
            job.start(imports + '/commit', multipart([...entries, ['active', String(active)]]), matches);
            setPreview(null);
          }}>Nhập {ready} tệp hợp lệ</button>}
      </div>
      <Feedback state={action} loading="Đang kiểm tra nội dung…" />
      {preview && <Notice>{ready}/{files.length} tệp sẵn sàng. Chưa nhập vào kho. Máy chủ kiểm tra lại cả lô và bỏ qua tệp lỗi hoặc trùng.</Notice>}
      <div>{files.map((f, i) => <div className="wh-record" key={i + '-' + f.name}>
        <div><b>{f.name}</b><small>{fileSize(f.size)} · {errors[i] || preview?.[i].message}</small>
          {preview?.[i].content && <details><summary>Xem văn bản</summary><div className="wh-text" tabIndex={0}>{preview[i].content}</div></details>}
        </div>
        <span className={'wh-tag ' + (errors[i] || (preview && !preview[i].content) ? 'warn' : preview ? 'ok' : '')}>
          {errors[i] ? 'Không hợp lệ' : preview?.[i].status || 'Chưa kiểm tra'}</span>
        <button className="button" aria-label={'Bỏ ' + f.name} disabled={busy} onClick={() => change(files.filter((_, n) => n !== i))}>Bỏ</button>
      </div>)}</div>
    </>}
    <Job job={job} open={open} refresh={refresh} />
    {finished && <div className="actions">
      <button className="button" onClick={() => show('catalog')}>Xem danh mục</button>
      <button className="button" onClick={() => change([])}>Chọn lô mới</button>
    </div>}
  </div>;
}

async function readPending(path, options) {
  const rows = await api(path, options);
  if (!Array.isArray(rows) || !rows.every(isPending) || new Set(rows.map(r => r.ma_doan)).size !== rows.length) {
    throw new Error('Danh sách đoạn chờ không hợp lệ.');
  }
  return rows;
}

export function EmbeddingSync({ data, revision, refresh, open }) {
  const pending = useData(embeddings + '/pending', revision, readPending);
  const job = useJob(refresh);
  const verify = useOperation();
  const rows = pending.data || [];
  const ids = rows.map(row => row.ma_doan);
  const failures = new Set(job.report?.filter(r => r.status === 'Lỗi đồng bộ').map(r => r.ma_doan));
  const retry = ids.filter(id => failures.has(id));
  function verifyPending(requested) {
    verify.run(async signal => {
      // Another worker may have completed some of these IDs since the report.
      const latest = await readPending(embeddings + '/pending', { signal });
      const remaining = new Set(latest.map(row => row.ma_doan));
      const confirmed = requested.filter(id => remaining.has(id));
      if (signal.aborted) return;
      if (!confirmed.length) refresh();
      else sync(confirmed);
    });
  }
  function sync(segment_ids) {
    if (!segment_ids.length || job.busy || !pending.data) return;
    const requested = new Set(segment_ids);
    job.start(embeddings + '/sync', { segment_ids }, results =>
      results.every(r => isPending(r) && requested.has(r.ma_doan)) && new Set(results.map(r => r.ma_doan)).size === results.length);
  }
  return <Panel className="wh-stack">
    <Coverage data={data} />
    <Job job={job} sync open={open} refresh={refresh} />
    <Load state={pending} retry={refresh} />
    {pending.data && !job.busy && <>
      <div className="wh-title"><h3>Đang chờ · {rows.length} đoạn</h3>
        <div className="actions">
          {retry.length > 0 && <button className="button primary" disabled={verify.busy} onClick={() => verifyPending(retry)}>Thử lại {retry.length} đoạn bị lỗi</button>}
          {ids.length > retry.length && <button className={job.error || retry.length ? 'button' : 'button primary'} disabled={verify.busy}
            onClick={() => job.error || job.report ? verifyPending(ids) : sync(ids)}>Đồng bộ {ids.length} đoạn</button>}
        </div>
      </div>
      <Feedback state={verify} loading="Đang đối chiếu các đoạn còn thiếu…" />
      {failures.size > 0 && !retry.length && <Notice>Không còn đoạn lỗi nào trong danh sách chờ để thử lại.</Notice>}
      {!rows.length ? <Notice>Không có đoạn chờ đồng bộ.</Notice> :
        <Slice rows={rows}>{items => <div>{items.map(r => <div className="wh-record" key={r.ma_doan}>
          <div><b>{displayTitle(r.tieu_de)}</b><small>Tài liệu #{r.ma_tai_lieu} · Đoạn thứ {r.thu_tu_doan + 1}</small></div>
          <span className="wh-tag warn">Đoạn #{r.ma_doan}</span>
          <button className="button" onClick={() => open(r.ma_tai_lieu)}>Mở #{r.ma_tai_lieu}</button>
        </div>)}</div>}</Slice>}
    </>}
  </Panel>;
}
