import { useState } from 'react';
import { Feedback, Field, FilePreview, Notice, Pagination, Panel, Tabs } from '../components/ui';
import { useData, useFilePreview } from '../hooks/requests';
import { api } from '../services/api';
import { DropFiles, fileError, fileSize, Load, references, status, useDirectory, useOperation, validId, versionName } from './warehouseShared';
import { BulkImport } from './WarehouseJobs';

export function AddDocument(props) {
  const [mode, setMode] = useState(0);
  return <Panel>
    <Tabs name="Cách thêm tài liệu" labels={['Thêm một tài liệu', 'Nhập nhiều tệp']} active={mode} change={setMode}>
      <div hidden={mode !== 0}><ReferenceForm {...props} /></div>
      <div hidden={mode !== 1}><BulkImport {...props} /></div>
    </Tabs>
  </Panel>;
}

function ChooseDocument({ revision, choose }) {
  const list = useDirectory(references, { search: '' }, revision, 'search');
  return <div className="wh-stack">
    <Field label="Tìm tài liệu cần tạo phiên bản"><input type="search" value={list.draft.search}
      onChange={e => list.change('search', e.target.value)} /></Field>
    {!list.pending && <>
      <Load state={list} retry={list.reload} />
      {list.data && !list.rows.length && <Notice>Không tìm thấy tài liệu phù hợp.</Notice>}
      <div className="wh-items">{list.rows.map(row => <button className="wh-row" key={row.ma_tai_lieu}
        onClick={() => choose(row.ma_tai_lieu)}>#{row.ma_tai_lieu} · {row.tieu_de}</button>)}</div>
      <Pagination {...list.pagination} />
    </>}
  </div>;
}

export function CreateVersion(props) {
  const { target, setTarget, revision } = props;
  return <Panel title="Tạo phiên bản mới">
    {!target && <ChooseDocument revision={revision} choose={setTarget} />}
    <div hidden={!target}><ReferenceForm {...props} version /></div>
  </Panel>;
}

function ReferenceForm({ version, target, setTarget, revision, refresh, open, show }) {
  const [mode, setMode] = useState(0);
  const [content, setContent] = useState('');
  const [saved, setSaved] = useState(null);
  const [errors, setErrors] = useState({});
  const action = useOperation();
  const preview = useFilePreview(fileError);
  const id = version ? target : saved?.ma_tai_lieu;
  const detail = useData(validId(id) ? references + '/' + id : null, revision);
  const doc = detail.data?.ma_tai_lieu === id ? detail.data : null;
  const result = saved?.ma_tai_lieu === id && doc?.versions.find(v => v.ma_phien_ban_tai_lieu === saved.ma_phien_ban_tai_lieu);
  function clear() { setErrors({}); action.clear(); setSaved(null); }
  function submit(e) {
    e.preventDefault();
    const form = e.currentTarget;
    const values = new FormData(form);
    const text = mode ? preview.data?.text : content;
    const fields = {};
    if (!version && !values.get('title')?.trim()) fields.title = 'Nhập tiêu đề tài liệu.';
    if (!text?.trim()) fields.content = mode ? 'Chọn tệp có nội dung hợp lệ.' : 'Nhập nội dung văn bản.';
    setErrors(fields);
    if (Object.keys(fields).length || (version && !doc)) {
      form.querySelector(fields.title ? '[name=title]' : mode ? '[type=file]' : '[name=content]')?.focus();
      return;
    }
    const body = {
      content: text, source_type: mode ? 'upload' : 'manual', source_filename: mode ? preview.data.filename : null,
      version_note: values.get('version_note'),
      ...(!version && { title: values.get('title'), description: values.get('description'), active: values.has('active') }),
    };
    action.run(async signal => {
      const value = await api(version ? references + '/' + id + '/versions' : references, { method: 'POST', body, signal });
      if (signal.aborted) return;
      if (!validId(value?.ma_tai_lieu) || !validId(value?.ma_phien_ban_tai_lieu) || (version && value.ma_tai_lieu !== id)) {
        throw new Error('Chưa xác nhận được mã tài liệu và phiên bản. Hãy kiểm tra danh mục trước khi gửi lại.');
      }
      form.reset();
      setContent('');
      preview.setFile(null);
      setSaved(value);
      refresh();
    });
  }
  return <form className="wh-stack" noValidate onSubmit={submit} onChange={clear}>
    <Load state={detail} retry={refresh} />
    {version && <div className="wh-title">
      {doc && <div><h3>#{id} · {doc.tieu_de}</h3>
        <small>{status(doc.dang_hoat_dong)} · Hiện hành {versionName(doc.latest_version)} · Mới nhất {versionName(doc.latest_version)}</small></div>}
      <button type="button" className="button" disabled={action.busy} onClick={() => { clear(); setTarget(null); }}>Đổi tài liệu</button>
    </div>}
    {saved && saved.ma_tai_lieu === id && <div className="wh-stack">
      <Notice tone="success">{version ? 'Đã tạo phiên bản v' + saved.so_phien_ban : 'Đã thêm tài liệu tham chiếu'} · #{id} · {doc?.tieu_de || saved.tieu_de} · {versionName(saved)}
        {result && <p>{result.segments.filter(s => s.has_vector).length}/{result.segments.length} đoạn có embedding.</p>}</Notice>
      <div className="actions"><button type="button" className="button" onClick={() => open(id, saved.so_phien_ban)}>Mở trong Danh mục</button>
        {result?.segments.some(s => !s.has_vector) && <button type="button" className="button" onClick={() => show('sync')}>Mở đồng bộ</button>}</div>
    </div>}
    <fieldset className="wh-stack" disabled={action.busy}>
      {!version && <>
        <Field label="Tiêu đề tài liệu (bắt buộc)"><input name="title" maxLength={250} required aria-invalid={!!errors.title} /></Field>
        <Notice tone="error">{errors.title}</Notice>
        <Field label="Mô tả nguồn (tùy chọn)"><textarea name="description" maxLength={2000} rows={2} /></Field>
      </>}
      <Field label="Ghi chú thay đổi (tùy chọn)"><input name="version_note" maxLength={1000} /></Field>
      <Tabs name="Nguồn tài liệu" labels={['Nhập văn bản', 'Tải tệp']} active={mode} change={n => { clear(); setMode(n); }}>
        {mode ? <FilePreview preview={preview}>
          <DropFiles busy={action.busy} choose={files => {
            clear();
            preview.setFile(files.length === 1 ? files[0] : null);
            if (files.length !== 1) setErrors({ content: 'Chỉ chọn một tệp cho mỗi phiên bản.' });
          }} />
          {preview.file && <div className="actions"><span>{preview.file.name} · {fileSize(preview.file.size)}</span>
            <button type="button" className="button" onClick={() => { clear(); preview.setFile(null); }}>Bỏ tệp</button>
            {preview.error && !fileError(preview.file) && <button type="button" className="button" onClick={preview.retry}>Đọc lại</button>}
          </div>}
        </FilePreview> : <Field label={version ? 'Nội dung phiên bản mới (bắt buộc)' : 'Nội dung văn bản tham chiếu (bắt buộc)'}>
          <textarea name="content" rows={6} required value={content} aria-invalid={!!errors.content} onChange={e => setContent(e.target.value)} /></Field>}
        <Notice tone="error">{errors.content}</Notice>
      </Tabs>
      {!version && <label className="check-field"><input type="checkbox" name="active" defaultChecked />Đưa vào kho đối chiếu sau khi lưu</label>}
    </fieldset>
    <Feedback state={action} loading="Đang lưu phiên bản và tạo embedding…" />
    <div><button className="button primary" disabled={action.busy || (version && !doc) || Boolean(mode && !preview.data)}>
      {version ? 'Tạo phiên bản mới' : 'Lưu tài liệu tham chiếu'}</button></div>
  </form>;
}
