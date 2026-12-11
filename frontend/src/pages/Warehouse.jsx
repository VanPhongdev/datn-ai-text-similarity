import { useState } from 'react';
import { api, multipart, streamBatch } from '../services/api';
import { Bars, Donut, Points } from '../components/charts';
import { Feedback, Field, FilePreview, Metrics, Notice, Page, Pagination, Panel, Select, Table, Tabs } from '../components/ui';
import { useAction, useData, useFilePreview, useListPage } from '../hooks/requests';
import { displayTitle, referenceSources } from '../utils/format';

const prefix = '/admin';
const warehouseTabs = ['Tổng quan kho', 'Danh sách & Chi tiết tài liệu', 'Thêm tài liệu tham chiếu', 'Tạo phiên bản mới', 'Đồng bộ embedding', 'Lịch sử phiên bản'];
const sourceName = value => referenceSources.find(([code]) => code === value)?.[1] || value;
const docOptions = rows => rows.map(row => [row.ma_tai_lieu, `#${row.ma_tai_lieu} · ${row.tieu_de}`]);
const labelStatus = row => row.dang_hoat_dong ? 'Đang kích hoạt' : 'Ngừng sử dụng';
const documentColumns = [
  ['Mã', 'ma_tai_lieu'], ['Tiêu đề', 'tieu_de'], ['Trạng thái', labelStatus],
  ['Số phiên bản', 'so_phien_ban_hien_co'], ['Phiên bản hiện tại', row => `v${row.so_phien_ban_hien_tai}`],
  ['Nguồn', 'loai_nguon'], ['Người cập nhật', 'nguoi_tao_moi_nhat'], ['Cập nhật lúc', 'ngay_cap_nhat'],
];

export function Warehouse() {
  const [tab, setTab] = useState(0);
  const [revision, setRevision] = useState(0);
  const [selectedId, setSelectedId] = useState('');
  const [notice, setNotice] = useState('');
  const overview = useData(prefix + '/references/overview', revision);
  const data = overview.data;
  const refresh = (message = '', id) => {
    if (id) setSelectedId(String(id));
    setNotice(message);
    setRevision(value => value + 1);
  };
  const props = { refresh, revision, selectedId, setSelectedId };
  return <Page title="Quản lý kho tài liệu tham chiếu" description="Theo dõi kho đối chiếu, quản lý tài liệu, phiên bản và embedding.">
    <Notice tone="success">{notice}</Notice>
    <Feedback state={overview} />
    {data && <Metrics items={ [['Tổng tài liệu', data.stats.total_docs], ['Đang hoạt động', data.stats.active_docs],
      ['Loại nguồn', data.sources.length], ['Đoạn có embedding', `${data.ready}/${data.required}`] ]} />}
    <Tabs labels={warehouseTabs} active={tab} change={index => { setTab(index); setNotice(''); }} />
    {tab === 0 && <WarehouseOverview data={data} revision={revision} />}
    {tab === 1 && <Catalog {...props} />}
    {tab === 2 && <AddDocument {...props} />}
    {tab === 3 && <CreateVersion {...props} />}
    {tab === 4 && <EmbeddingSync {...props} />}
    {tab === 5 && <VersionHistory revision={revision} />}
  </Page>;
}

function WarehouseOverview({ data, revision }) {
  const [mode, setMode] = useState('cumulative');
  const recent = useData(prefix + '/references?limit=5', revision);
  if (!data) return null;
  let count = 0;
  const timeline = data.timeline.map(([label, added, updated]) => ({ label, added, updated, value: count += added }));
  return <>
    <div className="split">
      <Donut title="Trạng thái tài liệu" unit="tài liệu" values={ [
        ['Đang hoạt động', data.stats.active_docs, '#365da9'], ['Ngừng sử dụng', data.stats.inactive_docs, '#a1aec2'],
      ] } />
      <Bars title="Tài liệu theo loại nguồn" rows={data.sources.map(([source, value]) => ({ label: sourceName(source), value }))} />
    </div>
    <div className="panel"><Select label="Thống kê theo thời gian" value={mode} onChange={setMode}
      options={ [['cumulative', 'Lũy kế theo ngày tạo'], ['daily', 'Tài liệu thêm và có phiên bản mới theo ngày']] } /></div>
    {mode === 'cumulative' ? <Points title="Tài liệu lũy kế" connect="step" rows={timeline} max={Math.max(1, count)} />
      : <Bars title="Biến động kho theo ngày" rows={timeline} series={ [['added', 'Tài liệu thêm'], ['updated', 'Tài liệu có phiên bản mới']] } />}
    <Panel title="Tình trạng chỉ mục so khớp">
      <p>Tài liệu đang đưa vào kho: <b>{data.stats.active_docs}</b> · Tài liệu ngừng sử dụng: <b>{data.stats.inactive_docs}</b> · Tổng số đoạn tham chiếu: <b>{data.stats.total_segments}</b></p>
      {!data.required ? <Notice>Chưa có đoạn đang hoạt động cần lập chỉ mục.</Notice>
        : <><progress max={data.required} value={data.ready} aria-label="Độ phủ embedding" />
          <p>{data.ready}/{data.required} đoạn có vector tương thích · {data.required - data.ready} đoạn còn thiếu</p></>}
    </Panel>
    <Panel title="Tài liệu cập nhật gần đây"><Feedback state={recent} />
      {recent.data && <Table rows={recent.data} columns={documentColumns} />}</Panel>
  </>;
}

function Catalog({ revision, refresh, selectedId, setSelectedId }) {
  const [filters, setFilters] = useState({ search: '', status: 'all', source_filter: 'all' });
  const [page, setPage] = useState(0);
  const change = (key, value) => { setPage(0); setFilters(old => ({ ...old, [key]: value })); };
  const state = useListPage(prefix + '/references', page, filters, revision);
  const rows = state.rows;
  const id = rows.find(row => String(row.ma_tai_lieu) === selectedId)?.ma_tai_lieu || rows[0]?.ma_tai_lieu;
  const detail = useData(id ? `${prefix}/references/${id}` : null, revision);
  return <>
    <Panel title="Danh mục tài liệu">
      <div className="filters pad-bottom">
        <Field label="Tìm kiếm tài liệu"><input value={filters.search} onChange={event => change('search', event.target.value)} /></Field>
        <Select label="Trạng thái hoạt động" value={filters.status} onChange={value => change('status', value)}
          options={ [['all', 'Tất cả'], ['active', 'Đang kích hoạt'], ['inactive', 'Ngừng sử dụng']] } />
        <Select label="Loại nguồn" value={filters.source_filter} onChange={value => change('source_filter', value)} options={referenceSources} />
      </div>
      <Feedback state={state} />
      {state.data && <Table rows={rows} columns={documentColumns} empty="Không tìm thấy tài liệu tham chiếu nào phù hợp với điều kiện lọc." />}
      <Pagination page={page} setPage={setPage} hasNext={state.hasNext} loading={state.loading} />
    </Panel>
    {id && <Panel title="Chi tiết tài liệu & Trạng thái kích hoạt">
      <Select label="Chọn tài liệu để xem chi tiết và thao tác" value={id} onChange={setSelectedId} options={docOptions(rows)} />
      <Feedback state={detail} />
      {detail.data && <DocumentDetail key={id + '-' + revision} doc={detail.data} refresh={refresh} />}
    </Panel>}
  </>;
}

function DocumentDetail({ doc, refresh }) {
  const [confirm, setConfirm] = useState(false);
  const action = useAction();
  const active = doc.dang_hoat_dong;
  return <div className="form-grid pad-top">
    <div><h3>#{doc.ma_tai_lieu} · {doc.tieu_de}</h3>
      {doc.mo_ta && <p>{doc.mo_ta}</p>}
      <p className="muted">{labelStatus(doc)} · Ngày tạo {doc.ngay_tao} · Cập nhật {doc.ngay_cap_nhat || '—'} · {doc.versions.length} phiên bản</p></div>
    <div className="actions align-end">
      <label className="check-field"><input type="checkbox" checked={confirm} onChange={event => setConfirm(event.target.checked)} />
        Tôi xác nhận muốn {active ? 'ngừng sử dụng tài liệu này' : 'đưa tài liệu này vào kho đối chiếu'}</label>
      <button className={active ? 'button danger' : 'button primary'} disabled={!confirm || action.busy} onClick={() => action.run(async () => {
        await api(`${prefix}/references/${doc.ma_tai_lieu}/status`, { method: 'PATCH', body: { active: !active } });
        refresh(active ? 'Đã ngừng sử dụng tài liệu khỏi kho so khớp.' : 'Đã kích hoạt tài liệu và đưa vào kho so khớp.', doc.ma_tai_lieu);
      })}>{active ? 'Ngừng sử dụng tài liệu' : 'Kích hoạt tài liệu'}</button>
    </div>
    <Feedback state={action} />
    <h3>Các đoạn tham chiếu của phiên bản hiện tại</h3>
    {doc.current_segments.length ? doc.current_segments.map(seg => <details key={seg.ma_doan} open>
      <summary>Đoạn #{seg.thu_tu_doan + 1} ({seg.loai_phan_doan}) · {seg.has_vector ? 'Đã có vector' : 'Chưa tạo vector'}</summary>
      <p>{seg.noi_dung_goc}</p><p className="muted">Vị trí [{seg.vi_tri_bat_dau}:{seg.vi_tri_ket_thuc}] · Chuẩn hóa: {Array.from(seg.noi_dung_chuan_hoa).length} ký tự</p>
    </details>) : <Notice>Phiên bản hiện tại chưa có đoạn tham chiếu nào.</Notice>}
    <h3>Lịch sử các phiên bản của tài liệu</h3>
    {doc.versions.length ? doc.versions.map(version => <details key={version.ma_phien_ban_tai_lieu}>
      <summary>Phiên bản v{version.so_phien_ban} · {version.ngay_tao} · {version.nguoi_tao} · {version.loai_nguon} {version.ten_tap_tin_nguon} · {version.ghi_chu_thay_doi || 'Không có ghi chú'}</summary>
      <small className="muted">SHA-256: {version.hash_noi_dung || '—'}</small><pre className="document compact">{version.van_ban_goc}</pre>
    </details>) : <Notice>Chưa có phiên bản nào được ghi nhận.</Notice>}
  </div>;
}

function AddDocument({ refresh }) {
  const [mode, setMode] = useState(0);
  return <Panel title="Thêm tài liệu tham chiếu mới vào kho">
    <Tabs labels={['Thêm một tài liệu', 'Nhập nhiều tệp']} active={mode} change={setMode} />
    {mode ? <BulkImport refresh={refresh} /> : <ReferenceForm refresh={refresh} />}
  </Panel>;
}

function CreateVersion({ refresh, revision }) {
  const [page, setPage] = useState(0);
  const [search, setSearch] = useState('');
  const list = useListPage(prefix + '/references', page, { search }, revision);
  return <Panel title="Tạo phiên bản mới cho tài liệu hiện có">
    <Field label="Tìm tài liệu cần tạo phiên bản"><input value={search}
      onChange={event => { setPage(0); setSearch(event.target.value); }} /></Field>
    <Feedback state={list} />
    <Pagination page={page} setPage={setPage} hasNext={list.hasNext} loading={list.loading} />
    {list.data && (list.rows.length ? <ReferenceForm documents={list.rows} refresh={refresh} />
      : <Notice>Chưa có tài liệu tham chiếu để tạo phiên bản.</Notice>)}
  </Panel>;
}

function ReferenceForm({ documents, refresh }) {
  const [mode, setMode] = useState(0);
  const [content, setContent] = useState('');
  const [selection, select] = useState('');
  const preview = useFilePreview();
  const action = useAction();
  const version = Boolean(documents);
  const id = documents?.find(row => String(row.ma_tai_lieu) === selection)?.ma_tai_lieu || documents?.[0]?.ma_tai_lieu;
  return <form className="form-grid" onSubmit={event => {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    const body = {
      content: mode ? preview.data?.text || '' : content,
      source_type: mode ? 'upload' : 'manual', source_filename: mode ? preview.data?.filename : null,
      version_note: values.get('version_note'),
      ...(!version ? { title: values.get('title'), description: values.get('description'), active: values.has('active') } : {}),
    };
    action.run(async () => {
      const result = await api(version ? `${prefix}/references/${id}/versions` : prefix + '/references', { method: 'POST', body });
      form.reset();
      preview.setFile(null);
      setContent('');
      refresh(version ? `Đã tạo phiên bản v${result.so_phien_ban} cho tài liệu #${id} thành công.`
        : `Đã thêm tài liệu tham chiếu #${result.ma_tai_lieu}.`, result.ma_tai_lieu);
    });
  }}>
    <fieldset className="form-grid" disabled={action.busy}>
      {version ? <Select label="Chọn tài liệu cần cập nhật phiên bản" value={id} onChange={select} options={docOptions(documents)} />
        : <>
          <Field label="Tiêu đề / Mã tài liệu"><input name="title" required /></Field>
          <Field label="Mô tả / Ghi chú nguồn gốc"><textarea name="description" rows={3} /></Field>
        </>}
      <Field label={version ? 'Ghi chú thay đổi (bắt buộc)' : 'Ghi chú khởi tạo phiên bản v1'}>
        <input name="version_note" defaultValue={version ? '' : 'Khởi tạo tài liệu tham chiếu'} />
      </Field>
      {!version && <label className="check-field"><input name="active" type="checkbox" defaultChecked />Kích hoạt đưa vào kho so khớp ngay sau khi lưu</label>}
      <Tabs labels={['Nhập văn bản trực tiếp', 'Tải tệp (.txt, .docx)']} active={mode} change={setMode} />
      {mode ? <FilePreview preview={preview} /> : <Field label={version ? 'Nội dung phiên bản mới' : 'Nội dung văn bản tham chiếu'}>
        <textarea rows={7} value={content} onChange={event => setContent(event.target.value)} /></Field>}
    </fieldset>
    <Feedback state={action} loading={version ? 'Đang lưu phiên bản mới và đồng bộ kho vector…' : 'Đang lưu tài liệu và cập nhật chỉ mục vector…'} />
    <div className="actions"><button className="button primary" disabled={action.busy || Boolean(mode && preview.loading)}>
      {version ? 'Tạo phiên bản mới' : 'Lưu tài liệu tham chiếu'}</button></div>
  </form>;
}

const importColumns = [['Tệp', 'filename'], ['Tiêu đề', 'title'], ['Trạng thái', 'status'], ['Chi tiết', 'message']];
const pendingColumns = [['Mã tài liệu', 'ma_tai_lieu'], ['Tiêu đề', row => displayTitle(row.tieu_de)], ['Thứ tự đoạn', row => row.thu_tu_doan + 1], ['Mã đoạn', 'ma_doan']];

function Progress({ progress }) {
  return progress && <div className="batch-progress">
    <progress value={progress.done} max={progress.total} aria-label="Tiến độ xử lý" /><small>Đã xử lý {progress.done}/{progress.total}</small>
  </div>;
}

function BulkImport({ refresh }) {
  const [files, setFiles] = useState([]);
  const [active, setActive] = useState(true);
  const [preview, setPreview] = useState(null);
  const [report, setReport] = useState(null);
  const [progress, setProgress] = useState(null);
  const action = useAction();
  const ready = preview?.filter(row => row.content != null).length || 0;
  const fileEntries = () => files.map(file => ['files', file]);
  return <div className="form-grid">
    <p className="muted">Mỗi tệp hợp lệ tạo một tài liệu mới với phiên bản v1.</p>
    <Field label="Chọn các tệp TXT hoặc DOCX"><input type="file" multiple accept=".txt,.docx" disabled={action.busy} onChange={event => {
      setFiles(Array.from(event.target.files)); setPreview(null); setReport(null); action.clear();
    }} /></Field>
    <label className="check-field"><input type="checkbox" checked={active} onChange={event => setActive(event.target.checked)} disabled={action.busy} />Đưa các tệp đã nhập vào kho đối chiếu</label>
    <div className="actions">
      <button className="button" disabled={!files.length || action.busy} onClick={() => action.run(async () => {
        setPreview(await api(prefix + '/reference-import/preview', { method: 'POST', body: multipart(fileEntries()) }));
        setReport(null);
        setProgress(null);
      })}>Kiểm tra danh sách tệp</button>
      {preview && <button className="button primary" disabled={!ready || action.busy} onClick={() => action.run(async () => {
        setProgress(null);
        const result = await streamBatch(prefix + '/reference-import/commit', multipart([...fileEntries(), ['active', String(active)]]), setProgress);
        setReport(result);
        setPreview(null);
        refresh();
      })}>Nhập {ready} tệp hợp lệ</button>}
    </div>
    <Feedback state={action} loading="Đang xử lý danh sách tệp…" /><Progress progress={progress} />
    {preview && <Table rows={preview} columns={importColumns} />}
    {report && <><h3>Kết quả lô import gần nhất</h3><Table rows={report} columns={importColumns} /></>}
  </div>;
}

function EmbeddingSync({ refresh, revision }) {
  const pending = useData(prefix + '/embeddings/pending', revision);
  const [report, setReport] = useState(null);
  const [progress, setProgress] = useState(null);
  const action = useAction();
  const rows = pending.data || [];
  const ids = rows.map(row => row.ma_doan);
  const failed = (report || []).filter(row => row.status === 'Lỗi đồng bộ' && ids.includes(row.ma_doan)).map(row => row.ma_doan);
  const sync = segment_ids => action.run(async () => {
    setProgress(null);
    setReport(await streamBatch(prefix + '/embeddings/sync', { segment_ids }, setProgress));
    refresh();
  });
  return <Panel title="Đồng bộ embedding còn thiếu">
    <Feedback state={pending} />
    {pending.data && (rows.length ? <>
      <Table rows={rows} columns={pendingColumns} />
      <div className="actions pad-top">
        <button className="button primary" disabled={action.busy} onClick={() => sync(ids)}>Đồng bộ {ids.length} đoạn</button>
        {failed.length > 0 && <button className="button" disabled={action.busy} onClick={() => sync(failed)}>Thử lại {failed.length} đoạn bị lỗi</button>}
      </div>
    </> : <Notice>Các đoạn đang hoạt động đều đã có embedding tương thích hoặc kho chưa có đoạn cần lập chỉ mục.</Notice>)}
    <Feedback state={action} loading="Đang chuẩn bị mô hình và đồng bộ…" /><Progress progress={progress} />
    {report && <div className="pad-top"><h3>Kết quả đồng bộ gần nhất</h3>
      <Table rows={report} empty="Các đoạn đã được đồng bộ hoặc phiên bản đã thay đổi trước khi bắt đầu."
        columns={ [['Mã đoạn', 'ma_doan'], ['Tài liệu', row => displayTitle(row.tieu_de)], ['Trạng thái', 'status'], ['Chi tiết', 'message']] } />
    </div>}
  </Panel>;
}

function VersionHistory({ revision }) {
  const [filters, setFilters] = useState({ source: 'all', creator: '', start_date: '', end_date: '' });
  const [page, setPage] = useState(0);
  const state = useListPage(prefix + '/reference-versions', page, filters, revision);
  const change = (key, value) => { setPage(0); setFilters(old => ({ ...old, [key]: value })); };
  return <Panel title="Lịch sử phiên bản trong kho">
    <div className="filters pad-bottom">
      <Select label="Loại nguồn phiên bản" value={filters.source} onChange={value => change('source', value)} options={referenceSources} />
      <Field label="Người tạo phiên bản"><input value={filters.creator} onChange={event => change('creator', event.target.value)} /></Field>
      <Field label="Từ ngày"><input type="date" value={filters.start_date} onChange={event => change('start_date', event.target.value)} /></Field>
      <Field label="Đến ngày"><input type="date" value={filters.end_date} onChange={event => change('end_date', event.target.value)} /></Field>
    </div>
    <Feedback state={state} />
    {state.data && <Table rows={state.rows} empty="Chưa có phiên bản tài liệu phù hợp với bộ lọc."
      columns={ [['Mã tài liệu', 'ma_tai_lieu'], ['Tiêu đề', row => displayTitle(row.tieu_de)], ['Phiên bản', 'so_phien_ban'], ['Nguồn', 'loai_nguon'],
        ['Tệp nguồn', 'ten_tap_tin_nguon'], ['Người tạo', 'nguoi_tao'], ['Ngày tạo', 'ngay_tao'], ['Ghi chú', 'ghi_chu_thay_doi']] } />}
    <Pagination page={page} setPage={setPage} hasNext={state.hasNext} loading={state.loading} />
  </Panel>;
}
