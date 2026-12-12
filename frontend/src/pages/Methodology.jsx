import { useMemo, useState } from 'react';
import { Feedback, Notice, Page, Panel, Select, Tabs } from '../components/ui';
import { useData } from '../hooks/requests';
import { formatNumber } from '../utils/format';
import { MethodologyOverview } from './MethodologyOverview';
import { ComparisonChart, ThresholdChart } from './ScientificCharts';
import { decimal, evaluation, leaders, method, missing, score, series } from './evaluationModel';
import './methodology.css';

const columns = [['threshold', 'Ngưỡng', v => decimal(v)], ...series.map(([key,label]) => [key,label,score])];
const benchmarkColumns = [
  ['model','Phương pháp', v => v], ['lexical_weight','α', v => decimal(v,2)], ...columns,
];
const detailColumns = [
  benchmarkColumns[0], ['test_pairs','Cặp test', formatNumber], ['dev_f1_at_selected_threshold','F1 dev', score],
  ...['tn','fp','fn','tp'].map(k => [k,k.toUpperCase(),formatNumber]),
];

function DataTable({ rows, caption, fields = columns, selected, metric }) {
  const best = metric ? leaders(rows, metric) : [];
  return <div className="sci-data">
    <div className="table-wrap" role="region" aria-label={caption} tabIndex={0}>
      <table><caption className="sr-only">{caption}</caption>
        <thead><tr>{fields.map(([key,label]) => <th scope="col" key={key}>{label}</th>)}</tr></thead>
        <tbody>{rows.map((row,i) => <tr key={i} aria-current={i === selected ? 'true' : undefined}>
          {fields.map(([key,,format],j) => {
            const Cell = j ? 'td' : 'th';
            return <Cell scope={j ? undefined : 'row'} key={key} data-field={key}
              aria-label={row[key] == null ? 'Không có dữ liệu' : undefined}
              className={key === metric && rows.length > 1 && best.includes(row) ? 'sci-best' : undefined}>
              {row[key] == null ? missing : format(row[key])}
            </Cell>;
          })}
        </tr>)}</tbody>
      </table>
    </div>
    <small>— Không có dữ liệu. Cuộn ngang trong bảng để xem thêm cột khi cần.</small>
  </div>;
}

function Group({ group, retry, name, children }) {
  return <>
    {!!group.skipped && <Notice tone="warning">Đã bỏ qua {group.skipped} dòng không hợp lệ.</Notice>}
    {group.items.length ? children : <div className="actions">
      <p role="status">Chưa có dữ liệu {name}.</p>
      <button className="button" onClick={retry}>Thử lại</button>
    </div>}
  </>;
}

function Survey({ group, retry, settings, update }) {
  const keys = [...group.groups.keys()];
  const label = group.groups.has(settings.group) ? settings.group : keys[0];
  const rows = group.groups.get(label) || [];
  const best = leaders(rows, 'f1_score');
  const selected = Math.max(0, rows.findIndex(r => r.threshold === settings.threshold));
  const hasScores = rows.some(row => series.some(([key]) => row[key] != null));
  return <>
    <Panel className="sci-stack" title="Khảo sát ngưỡng phân loại">
      <p>{keys.length <= 1 && !rows[0]?.model && !rows[0]?.dataset
        ? 'Khảo sát nội bộ dùng TF-IDF trên toàn bộ 100 cặp.' : label} Một cặp được dự đoán dương nếu điểm của đúng cặp đạt hoặc vượt ngưỡng.</p>
      <Group group={group} name="khảo sát ngưỡng" retry={retry}>
        {keys.length > 1 && <Select label="Nhóm khảo sát" options={keys} value={label}
          onChange={value => update({ group: value, hidden: [] })} />}
        {hasScores ? <ThresholdChart key={label} group={label} rows={rows} selected={selected}
          select={i => update({ ...settings, threshold: rows[i].threshold })}
          hidden={settings.hidden} setHidden={hidden => update({ ...settings, hidden })} />
          : <p>Chưa có giá trị chỉ số hợp lệ để vẽ đường.</p>}
        {best.length > 0 && <p className="sci-note">F1 cao nhất trong các mốc khảo sát
          <b> {score(best[0].f1_score)}</b> tại {best.length > 1 ? 'các ngưỡng' : 'ngưỡng'} {best.map(r => decimal(r.threshold)).join(' và ')}.</p>}
        <small>Chỉ các mốc đã đo có số liệu. Lựa chọn ở đây không đổi ngưỡng đánh dấu câu mặc định 0,50 hoặc ngưỡng chọn trên tập phát triển ViePAWS.</small>
      </Group>
    </Panel>
    {!!rows.length && <Panel title="Kết quả theo ngưỡng" className="sci-stack">
      <DataTable caption={'Khảo sát · ' + label} rows={rows} selected={selected} />
      <small>Nguồn · threshold_results.csv · {rows.length} mốc</small>
    </Panel>}
  </>;
}

function ExperimentDetails({ rows }) {
  const [index, setIndex] = useState(0);
  const selected = rows[index] ? index : 0;
  const row = rows[selected];
  const counts = [row.tn, row.fp, row.fn, row.tp];
  const complete = counts.every(n => n != null);
  const total = complete ? counts.reduce((sum, n) => sum + n, 0) : null;
  const conflict = complete && row.test_pairs != null && total !== row.test_pairs;
  return <details className="sci-extra">
    <summary>Chi tiết thực nghiệm và ma trận nhầm lẫn</summary>
    <div className="sci-stack">
      <DataTable caption="Chi tiết ViePAWS" fields={detailColumns} rows={rows} />
      <h3>Ma trận nhầm lẫn · ViePAWS</h3>
      <Select label="Phương pháp đối chiếu" value={selected} onChange={v => setIndex(Number(v))}
        options={rows.map((r, i) => [i, method(r)])} />
      {!complete ? <Notice>Chưa đủ số đếm để lập ma trận cho phương pháp này.</Notice>
        : conflict ? <Notice tone="warning">Tổng số đếm {formatNumber(total)} khác số cặp kiểm thử {formatNumber(row.test_pairs)}. Cần đối chiếu dữ liệu gốc.</Notice>
        : <div className="sci-matrix">
          <table>
            <caption>{method(row)} · Số cặp câu</caption>
            <thead><tr><th scope="col">Thực tế</th><th scope="col">Dự đoán âm</th><th scope="col">Dự đoán dương</th></tr></thead>
            <tbody>{[['Âm', 'tn', 'fp'], ['Dương', 'fn', 'tp']].map(([label, a, b]) =>
              <tr key={label}><th scope="row">{label}</th>
                {[a, b].map(k => <td key={k} data-count={k}>{k.toUpperCase()} <b>{formatNumber(row[k])}</b></td>)}
              </tr>)}</tbody>
          </table>
          <p role="status">Tổng {formatNumber(total)} cặp · {row.test_pairs == null ? 'Thiếu số cặp kiểm thử để đối chiếu' : 'Khớp số cặp kiểm thử'}</p>
        </div>}
    </div>
  </details>;
}

function Results({ data, retry, metric, change }) {
  const rows = data.benchmark.items;
  const counts = [...new Set(rows.map(r => r.test_pairs))];
  return <>
    <Panel className="sci-stack sci-vie" title="ViePAWS · Nhận diện diễn đạt lại">
      <p>Ngưỡng được chọn trên tập phát triển. {counts.length === 1 && counts[0] != null &&
        <>Tập kiểm thử có <b>{formatNumber(counts[0])} cặp câu</b>. </>}
        Các chỉ số này không đo độ chính xác phát hiện đạo văn của toàn hệ thống.</p>
      <Group group={data.benchmark} name="ViePAWS" retry={retry}>
        <ComparisonChart rows={rows} metric={metric} change={change} />
        <DataTable rows={rows} caption="Kết quả ViePAWS" fields={benchmarkColumns} metric={metric} />
        {!!rows.length && <ExperimentDetails rows={rows} />}
        <small>Nguồn · viepaws_results.csv · α là trọng số TF-IDF. Cột F1 dev ghi điểm trên tập phát triển tại ngưỡng đã chọn.</small>
      </Group>
    </Panel>
    <Panel className="sci-stack sci-independent" title="Kết quả trên tập kiểm thử độc lập">
      <p>Thí nghiệm TF-IDF nội bộ chia 100 cặp theo tỷ lệ 80/20. Ngưỡng được chọn trên phần hiệu chỉnh, sau đó đánh giá trên 20 cặp còn lại. Bộ từ vựng được học từ toàn bộ văn bản tham chiếu.</p>
      <Group group={data.independent} name="tập kiểm thử độc lập" retry={retry}>
        <DataTable rows={data.independent.items} caption="TF-IDF · Tập kiểm thử độc lập" />
        <small>Nguồn · independent_test_results.csv · Phạm vi và cách chia theo evaluate_independent.py. Đọc riêng với ViePAWS.</small>
      </Group>
    </Panel>
  </>;
}

export function Methodology() {
  const [tab, setTab] = useState(0);
  const [metric, setMetric] = useState('f1_score');
  const [settings, update] = useState({ hidden: [] });
  const [revision, setRevision] = useState(0);
  const state = useData('/admin/evaluation-results', revision);
  const data = useMemo(() => evaluation(state.data), [state.data]);
  const retry = () => setRevision(v => v + 1);
  return <div className="science sci-stack">
    <Page title="Phương pháp & đánh giá" description="Tìm hiểu cách đối chiếu văn bản và kiểm tra kết quả thực nghiệm." />
    <Tabs name="Phương pháp và đánh giá" labels={['Quy trình & công thức', 'Khảo sát ngưỡng', 'Kết quả thực nghiệm']} active={tab} change={setTab}>
      {!tab ? <MethodologyOverview /> : state.loading || state.error ?
        <Panel className="sci-stack">
          <Feedback state={state} loading="Đang tải kết quả thực nghiệm…" />
          {state.error && <div><button className="button" onClick={retry}>Thử lại</button></div>}
        </Panel> : tab === 1 ?
        <Survey group={data.survey} retry={retry} settings={settings} update={update} /> :
        <Results data={data} retry={retry} metric={metric} change={setMetric} />}
    </Tabs>
  </div>;
}
