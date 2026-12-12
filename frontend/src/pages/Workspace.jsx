import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { ArrowRight, BookOpen, FileText, FileUp, Search, Text, Undo2, Upload, X } from 'lucide-react';
import { Feedback, Field, FilePreview, Notice, Tabs } from '../components/ui';
import { useAction, useData, useFilePreview } from '../hooks/requests';
import { multipart, request } from '../services/api';
import { documentName, formatCheckTime, formatNumber, formatPercent, resultPath } from '../utils/format';
import './workspace.css';

const sample = 'Trí tuệ nhân tạo đang phát triển nhanh chóng. Các kỹ thuật học sâu dùng mạng nơ-ron nhân tạo giúp phân tích dữ liệu hiệu quả hơn. Chiều nay sinh viên khoa Công nghệ thông tin tham gia buổi bảo vệ đồ án tốt nghiệp tại hội trường.';

class InputError extends Error {}

function useCheck(select) {
  const action = useAction();
  const navigate = useNavigate();
  const pending = useRef(null);
  useEffect(() => () => pending.current?.abort(), []);

  const input = useRef(null);
  useEffect(() => {
    if (action.error instanceof InputError || [413, 422].includes(action.error?.status)) {
      input.current?.focus();
    }
  }, [action.error]);

  function submit(event, draft, preview) {
    event.preventDefault();
    if (pending.current || preview?.loading) return;
    input.current = event.currentTarget.querySelector(preview ? 'input[type=file]' : 'textarea');
    const controller = new AbortController();
    pending.current = controller;
    action.run(async () => {
      if (preview && !preview.data) {
        throw new InputError('Vui lòng chọn một tệp TXT hoặc DOCX hợp lệ.');
      }
      if (!preview && !draft.trim()) {
        throw new InputError('Vui lòng nhập nội dung văn bản cần kiểm tra.');
      }
      const body = multipart([preview ? ['file', preview.file] : ['text', draft]]);
      const response = await request('/checks', { method: 'POST', body, signal: controller.signal });
      const result = await response.json();
      const id = result.ma_lan_kiem_tra;
      if (response.status !== 201 || !Number.isSafeInteger(id) || id <= 0) {
        throw new Error('Chưa xác nhận được mã lượt kiểm tra.');
      }
      if (controller.signal.aborted) return;
      select(id, result);
      navigate(resultPath(id));
    }).finally(() => { pending.current = null; });
  }
  return { ...action, submit };
}

// Only elapsed time is known while the single POST is pending.
function CheckWaitMessage() {
  const [message, setMessage] = useState('Đang phân tích văn bản…');
  useEffect(() => {
    const timers = [
      [5000, 'Đang chờ kết quả kiểm tra văn bản…'],
      [15000, 'Lượt kiểm tra đang mất nhiều thời gian hơn dự kiến.'],
      [30000, 'Vẫn đang chờ kết quả kiểm tra. Vui lòng giữ trang này mở.'],
    ].map(([delay, text]) => setTimeout(() => setMessage(text), delay));
    return () => timers.forEach(clearTimeout);
  }, []);
  return message;
}

function CheckFeedback({ action }) {
  const uncertain = action.error && ![409, 413, 422].includes(action.error.status)
    && !(action.error instanceof InputError);
  return <>
    <Feedback state={action} loading={<CheckWaitMessage />} />
    {action.error?.status === 409 && <p>Hãy liên hệ quản trị viên để kiểm tra kho tài liệu tham chiếu.</p>}
    {action.error?.status === 413 && <p>Hãy giảm dung lượng tài liệu trước khi gửi lại.</p>}
    {action.error?.status === 422 && <p>Hãy kiểm tra lại nội dung hoặc chọn tệp khác.</p>}
    {uncertain && <p>Trước khi gửi lại, hãy <Link to="/lich-su">kiểm tra lịch sử</Link> để tránh tạo lượt trùng.</p>}
  </>;
}

function CheckButton({ disabled }) {
  return <button className="button primary" disabled={disabled}><Search size={17} />Kiểm tra văn bản</button>;
}

function LoadError({ retry, children }) {
  return <div className="load-error">
    <Notice tone="error">{children}</Notice>
    <button type="button" className="button" onClick={retry}>Thử lại</button>
  </div>;
}

function Resume({ recent, retryingList, selectedId, select }) {
  const [revision, setRevision] = useState(0);
  const match = recent.data?.find(row => row.ma_lan_kiem_tra === selectedId);
  // Keep a separately loaded document visible while only the list retries.
  const listFailed = recent.error || retryingList;
  const needDetail = selectedId && !match && (!recent.loading || retryingList);
  const detail = useData(needDetail ? `/checks/${selectedId}` : null, revision);
  const unavailable = [403, 404].includes(detail.error?.status);
  useEffect(() => {
    if (unavailable) select(null);
  }, [unavailable, select]);
  // A failed list request still permits a separate lookup of the latest check.
  const latest = useData(listFailed && !selectedId ? '/checks?limit=1' : null, revision);
  const row = match || detail.data?.summary || recent.data?.[0] || latest.data?.[0];
  let body;
  if ((recent.loading && !retryingList) || detail.loading || latest.loading) {
    body = <Feedback state={{ loading: true }} loading="Đang tìm tài liệu…" />;
  } else if ((detail.error && !unavailable) || latest.error) {
    body = <LoadError retry={() => setRevision(value => value + 1)}>Chưa tải được tài liệu để đọc tiếp.</LoadError>;
  } else if (row) {
    body = <>
      <h3>{documentName(row)}</h3>
      <p>{formatCheckTime(row)} · {row.loai_nguon_dau_vao === 'upload' ? 'Tệp tải lên' : 'Văn bản'}</p>
      {row.diem_tong_the != null && <p>Tỷ lệ tương đồng <strong>{formatPercent(row.diem_tong_the)}</strong></p>}
      <Link className="button" to={resultPath(row.ma_lan_kiem_tra)}>Mở kết quả <ArrowRight size={16} /></Link>
    </>;
  } else {
    body = <><h3>Chưa có lượt kiểm tra nào</h3><p>Dán văn bản hoặc tải tài liệu để bắt đầu lượt kiểm tra đầu tiên.</p></>;
  }
  return <section className="resume" aria-labelledby="resume-title">
    <h2 id="resume-title"><BookOpen size={18} />Đọc tiếp</h2>
    {body}
  </section>;
}

function RecentDocuments({ recent, retry }) {
  return <section className="panel recent-docs" aria-labelledby="recent-title">
    <header><h2 id="recent-title">Tài liệu gần đây</h2>
      <Link to="/lich-su">Xem lịch sử <ArrowRight size={16} /></Link>
    </header>
    {recent.error ? <LoadError retry={retry}>Không thể tải danh sách tài liệu gần đây.</LoadError> :
      <Feedback state={recent} loading="Đang tải tài liệu gần đây…" />}
    {recent.data?.length === 0 && <p className="muted">Năm tài liệu kiểm tra gần nhất sẽ xuất hiện ở đây.</p>}
    <ul>{recent.data?.map(row => {
      const id = row.ma_lan_kiem_tra;
      const Icon = row.loai_nguon_dau_vao === 'upload' ? FileText : Text;
      return <li key={id}>
        <Link to={resultPath(id)} className="recent-link">
          <span className="doc-icon"><Icon size={19} /></span>
          <span className="doc-info"><strong>{documentName(row)}</strong><small>{formatCheckTime(row)} · #{id}</small></span>
          <span className="doc-percent"><span className="sr-only">Tỷ lệ tương đồng </span>{formatPercent(row.diem_tong_the)}</span>
          <span className="open-doc">Mở kết quả <ArrowRight size={16} /></span>
        </Link>
      </li>;
    })}</ul>
  </section>;
}

export function Home({ select, selection, draft, setDraft }) {
  const [revision, setRevision] = useState(0);
  const recent = useData('/checks?limit=5', revision);
  const action = useCheck(select);
  return <>
    <div className="panel start-work">
      <form className="quick-check" onSubmit={event => action.submit(event, draft)}>
        <h1>Kiểm tra nhanh</h1>
        <p>Dán văn bản để đối chiếu với kho tài liệu tham chiếu.</p>
        <label className="sr-only" htmlFor="quick-text">Văn bản kiểm tra nhanh</label>
        <textarea id="quick-text" value={draft} disabled={action.busy} placeholder="Nhập hoặc dán văn bản…"
          onChange={event => { setDraft(event.target.value); action.clear(); }} />
        <div className="actions">
          <CheckButton disabled={action.busy} />
          <Link className="button" to="/kiem-tra-moi" state={{ upload: true }}><FileUp size={17} />Tải tài liệu</Link>
        </div>
        <CheckFeedback action={action} />
      </form>
      <Resume recent={recent} retryingList={revision > 0 && recent.loading} selectedId={selection?.result ? null : selection?.id} select={select} />
    </div>
    <RecentDocuments recent={recent} retry={() => setRevision(value => value + 1)} />
  </>;
}

function validateFile(file) {
  if (!/\.(txt|docx)$/i.test(file.name)) return 'Định dạng chưa được hỗ trợ. Hãy chọn tệp TXT hoặc DOCX.';
  if (!file.size) return 'Tệp rỗng. Hãy chọn tệp có nội dung văn bản.';
  if (file.size > 10 * 1024 * 1024) return 'Tệp vượt quá 10 MiB. Hãy chọn tệp nhỏ hơn.';
}

function UploadArea({ preview, clear, busy }) {
  const [dragging, setDragging] = useState(false);
  const [dropError, setDropError] = useState('');
  const picker = useRef(null);
  const { file, setFile, error } = preview;
  function choose(files) {
    if (busy) return;
    clear();
    setDragging(false);
    setDropError(files.length > 1 ? 'Mỗi lần chỉ chọn một tệp.' : '');
    setFile(files.length === 1 ? files[0] : null);
    picker.current.focus();
  }
  const invalidDocx = error?.status === 422 && error.message.includes('.docx');
  const state = invalidDocx ? { error: new Error('Tệp .docx không hợp lệ hoặc bị hỏng. Hãy chọn tệp khác.') } : preview;
  return <div className="upload-area">
    <FilePreview preview={state}>
      <div className={dragging ? 'drop-zone dragging' : 'drop-zone'}
        onDragOver={event => { event.preventDefault(); if (!busy) setDragging(true); }}
        onDragLeave={event => { if (!event.currentTarget.contains(event.relatedTarget)) setDragging(false); }}
        onDrop={event => { event.preventDefault(); choose(event.dataTransfer.files); }}>
        <Upload size={25} />
        <strong>{dragging ? 'Thả tệp vào đây' : 'Kéo thả tài liệu vào đây'}</strong>
        <p id="file-help">TXT hoặc DOCX · Tối đa 10 MiB mỗi tệp</p>
        <label className="button file-picker">
          <input className="sr-only" ref={picker} type="file" accept=".txt,.docx" aria-label="Chọn tệp văn bản"
            aria-describedby="file-help" onChange={event => {
              if (event.target.files.length) choose(event.target.files);
              event.target.value = '';
            }} />
          {file ? 'Đổi tệp' : 'Chọn tệp'}
        </label>
      </div>
      <Notice tone="error">{dropError}</Notice>
      {file && <div className="file-summary">
        <FileText size={19} />
        <div><strong>{file.name}</strong><small>{formatNumber(file.size)} byte</small></div>
        <button type="button" className="button" onClick={() => choose([])}><X size={16} />Bỏ tệp</button>
      </div>}
    </FilePreview>
    {error && !error.status && !validateFile(file) &&
      <button type="button" className="button" onClick={preview.retry}>Thử lại</button>}
  </div>;
}

function WordCount({ text }) {
  const normalized = text.normalize('NFC');
  let characters = 0;
  let words = 0;
  let inWord = false;
  for (const char of normalized) {
    characters++;
    const isWord = !/\s/u.test(char);
    if (isWord && !inWord) words++;
    inWord = isWord;
  }
  return <small>{formatNumber(characters)} ký tự · Khoảng {formatNumber(words)} từ</small>;
}

export function Submit({ select, draft, setDraft }) {
  const location = useLocation();
  const [mode, setMode] = useState(location.state?.upload ? 1 : 0);
  const [previous, setPrevious] = useState(null);
  const preview = useFilePreview(validateFile);
  const action = useCheck(select);
  const editor = useRef(null);

  function edit(value, remember = false) {
    setPrevious(remember && draft ? draft : null);
    setDraft(value);
    action.clear();
  }
  function replace(value, remember) {
    edit(value, remember);
    editor.current.focus();
  }
  return <>
    <header className="page-heading editor-heading">
      <div><h1>Kiểm tra mới</h1><p>Nhập văn bản hoặc tải một tài liệu để đối chiếu với kho tham chiếu.</p></div>
    </header>
    <form className="panel check-editor" onSubmit={event => action.submit(event, draft, mode ? preview : null)}>
      <fieldset disabled={action.busy}>
        <Tabs name="Nguồn đầu vào" labels={['Nhập văn bản', 'Tải tài liệu']} active={mode}
          change={index => { setMode(index); action.clear(); }}>
          {mode ? <UploadArea preview={preview} clear={action.clear} busy={action.busy} /> : <>
            <div className="editor-tools">
              {previous !== null && <button type="button" onClick={() => replace(previous, false)}><Undo2 size={15} />Hoàn tác</button>}
              <button type="button" onClick={() => replace(sample, true)}>Nạp văn bản mẫu</button>
              <button type="button" disabled={!draft} onClick={() => replace('', true)}>Xóa nội dung</button>
            </div>
            <Field label="Nội dung văn bản cần kiểm tra">
              <textarea ref={editor} value={draft} placeholder="Nhập hoặc dán nội dung cần đối chiếu…"
                onChange={event => edit(event.target.value)} />
            </Field>
          </>}
        </Tabs>
      </fieldset>
      <div className="editor-footer">
        {mode && !preview.data ? <small>{preview.file ? 'Tệp đã chọn' : 'Chưa chọn tệp'}</small>
          : <WordCount text={mode ? preview.data.text : draft} />}
        <CheckButton disabled={action.busy || Boolean(mode && (preview.loading || preview.error))} />
      </div>
      <CheckFeedback action={action} />
    </form>
    <details className="check-guide">
      <summary>Cách hệ thống đối chiếu</summary>
      <p>Hệ thống so sánh từng câu với nguồn tham chiếu dựa trên từ vựng và ngữ nghĩa.
        Trong Kết quả, mở chi tiết từng câu để xem đoạn nguồn và điểm tương đồng.
        Hãy đọc các đoạn này trong ngữ cảnh trước khi đánh giá tỷ lệ tương đồng của toàn văn bản.</p>
    </details>
  </>;
}
