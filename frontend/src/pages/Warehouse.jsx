import { memo, useEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Bars } from '../components/charts';
import { Metrics, Notice, Page, Panel, Select, Tabs } from '../components/ui';
import { useData } from '../hooks/requests';
import { api } from '../services/api';
import { formatNumber as number } from '../utils/format';
import { Coverage, Load, Slice, references, source } from './warehouseShared';
import { Catalog, VersionHistory } from './WarehouseCatalog';
import { AddDocument, CreateVersion } from './WarehouseForms';
import { EmbeddingSync } from './WarehouseJobs';
import './warehouse.css';

const tabs = {
  overview: 'Tổng quan', catalog: 'Danh mục / Chi tiết', add: 'Thêm tài liệu',
  version: 'Phiên bản mới', sync: 'Đồng bộ embedding', history: 'Lịch sử phiên bản',
};
const keys = Object.keys(tabs);

async function getOverview(path, options) {
  const data = await api(path, options);
  const stats = data?.stats;
  const counts = [data?.required, data?.ready, stats?.total_docs, stats?.active_docs, stats?.inactive_docs,
    stats?.total_versions, stats?.total_segments];
  if (counts.some(n => !Number.isSafeInteger(n) || n < 0) || data.ready > data.required
    || !Array.isArray(data.sources) || !Array.isArray(data.timeline)) {
    throw new Error('Số liệu kho chưa đầy đủ hoặc không hợp lệ.');
  }
  return data;
}

const Area = memo(({ children }) => children, (_, next) => !next.active);

export function Warehouse() {
  const location = useLocation();
  const initial = location.state?.openSync ? 'sync' : 'catalog';
  const [tab, setTab] = useState(initial);
  const [visited, setVisited] = useState({ [initial]: true });
  const [revision, setRevision] = useState(0);
  const [selection, select] = useState(null);
  const [target, setTarget] = useState(null);
  const [message, announce] = useState('');
  const overview = useData(references + '/overview', revision, getOverview);
  const data = overview.data;
  const stats = data?.stats;
  const root = useRef(null);
  const routeKey = useRef(location.key);
  function show(key, focus = true) {
    announce('');
    setVisited(old => ({ ...old, [key]: true }));
    setTab(key);
    if (focus) requestAnimationFrame(() => {
      const region = root.current?.querySelector(':scope > [role=tabpanel]');
      region?.focus({ preventScroll: true });
      root.current?.querySelector('.tabs')?.scrollIntoView({ block: 'start' });
    });
  }
  useEffect(() => {
    if (routeKey.current !== location.key) {
      routeKey.current = location.key;
      show(initial, false);
      select(null);
    }
  }, [location.key, initial]);
  const refresh = () => setRevision(n => n + 1);
  function open(id, version) {
    select({ id, version, external: true });
    show('catalog');
  }
  const common = { revision, refresh, open, show };
  // Keep drafts and running streams mounted. Hidden directories defer reload until reopened.
  const areas = {
    overview: data && <Overview data={data} show={show} />,
    catalog: <Catalog {...common} selection={selection} select={select} message={message} announce={announce}
      create={doc => { setTarget(doc.ma_tai_lieu); show('version'); }} />,
    add: <AddDocument {...common} />,
    version: <CreateVersion {...common} target={target} setTarget={setTarget} />,
    sync: <EmbeddingSync {...common} data={data} />,
    history: <VersionHistory {...common} />,
  };
  return <div className="warehouse wh-stack" ref={root}>
    <Page title="Quản lý kho" description="Quản lý tài liệu, phiên bản và chỉ mục đối chiếu."
      actions={<button className="button" onClick={refresh}>Làm mới kho</button>} />
    <Load state={overview} retry={refresh} />
    {stats && <Metrics items={[
      ['Tài liệu', number(stats.total_docs), number(stats.active_docs) + ' đang dùng · ' + number(stats.inactive_docs) + ' ngừng'],
      ['Phiên bản', number(stats.total_versions), 'Tất cả tài liệu'],
      ['Đoạn', number(stats.total_segments), 'Tất cả phiên bản'],
      ['Có embedding', number(data.ready), 'Trong ' + number(data.required) + ' đoạn cần dùng'],
    ]} />}
    <Tabs name="Quản lý kho" shortLabels={['Tổng quan', 'Danh mục', 'Thêm', 'Bản mới', 'Đồng bộ', 'Lịch sử']} labels={Object.values(tabs)} active={keys.indexOf(tab)} change={i => show(keys[i], false)}>
      {keys.filter(key => visited[key] && (tab === key || key !== 'overview')).map(key =>
        <section key={key} hidden={tab !== key} className="wh-stack" aria-label={tabs[key]}>
          <Area active={tab === key}>{areas[key]}</Area>
        </section>)}
    </Tabs>
  </div>;
}

function Overview({ data, show }) {
  const [mode, setMode] = useState('cumulative');
  let count = 0;
  const timeline = data.timeline.map(([label, added, updated]) => ({ label, added, updated, value: count += added }));
  return <>
    {!data.stats.total_docs && <Notice>Kho chưa có tài liệu. <button className="button" onClick={() => show('add')}>Thêm tài liệu</button></Notice>}
    <div className={data.sources.length ? 'split' : 'wh-stack'}>
      <Panel><Coverage data={data} open={() => show('sync')} /></Panel>
      {data.sources.length > 0 && <Bars title="Tài liệu theo nguồn mới nhất"
        rows={data.sources.map(([code, value]) => ({ label: source(code), value }))} />}
    </div>
    {timeline.length > 0 && <Panel className="wh-stack">
      <Select label="Thống kê theo thời gian" value={mode} onChange={setMode}
        options={[['cumulative', 'Lũy kế theo ngày tạo'], ['daily', 'Tài liệu thêm và có phiên bản mới theo ngày']]} />
      <Slice rows={timeline.reverse()}>{rows => mode === 'cumulative'
        ? <Bars title="Tài liệu lũy kế" rows={rows} max={Math.max(1, count)} />
        : <Bars title="Biến động kho theo ngày" rows={rows} series={[['added', 'Tài liệu thêm'], ['updated', 'Tài liệu có phiên bản mới']]} />}</Slice>
    </Panel>}
  </>;
}
