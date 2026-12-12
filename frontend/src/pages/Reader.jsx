import { Fragment, memo, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronDown, ChevronLeft, ChevronRight, FileText, Focus, History, List, Minimize2, PanelRight, ScrollText, X } from 'lucide-react';
import { Notice, Tabs } from '../components/ui';
import { formatCheckTime, reportPath } from '../utils/format';
import { describe, highlightedParts, indexDocument, level } from './readerModel';
import { Evidence, Outline, SourceSheet } from './Evidence';
import { Analysis, Metrics, References } from './ReaderAnalysis';
import './reader.css';

const tabNames = ['Đối chiếu văn bản', 'Nguồn tham chiếu', 'Phân tích nâng cao'];
const narrowScreen = matchMedia('(max-width: 760px)');
const defaultFilters = { flagged: false, order: 'text', source: '' };

function rove(event) {
  const item = event.currentTarget;
  const { key } = event;
  const target = { ArrowDown: item.nextElementSibling, ArrowRight: item.nextElementSibling,
    ArrowUp: item.previousElementSibling, ArrowLeft: item.previousElementSibling,
    Home: item.parentElement.firstElementChild, End: item.parentElement.lastElementChild }[key];
  if (target && target.matches('[data-index]')) {
    event.preventDefault();
    target.focus({ preventScroll: true });
    target.scrollIntoView({ block: 'nearest' });
  }
}

const Sentence = memo(function Sentence({ row, i, selected, text }) {
  const Tag = row.dang_chu_y ? 'mark' : 'span';
  return <Tag className={'sentence ' + level(row)} data-index={i} role="button" aria-pressed={selected}
    aria-label={describe(row) + '. ' + text} tabIndex={selected ? 0 : -1} title={describe(row)}
    onKeyDown={e => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        e.currentTarget.click();
      } else rove(e);
    }}>{text}</Tag>;
});

function Paper({ data, model, current, original, choose, paper }) {
  const text = data.summary.van_ban_chuan_hoa_dau_vao || data.preprocessing?.normalized_text;
  const spans = useMemo(() => highlightedParts(text, model.sentences), [text, model]);
  function pick(event) {
    const item = event.target.closest('.sentence');
    if (!item || (event.detail && !window.getSelection().isCollapsed)) return;
    choose(Number(item.dataset.index), null, true);
  }
  return <div className="paper-scroll" ref={paper} tabIndex={0} role="region" aria-label="Vùng đọc tài liệu">
    <article className="document reading-paper" onClick={pick}>
      {original ? data.summary.van_ban_goc_dau_vao || data.preprocessing?.original_text || 'Chưa lưu bản gốc.'
        : spans ? <>{spans.parts.map(({ i, before, text: part }) =>
          <Fragment key={model.sentences[i].row.thu_tu_doan}>{before}<Sentence row={model.sentences[i].row} i={i}
            selected={current === i} text={part} /></Fragment>)}{spans.tail}</>
          : model.sentences.map(({ row, i }) => <p key={row.thu_tu_doan}>
            <small>Câu {row.thu_tu_doan + 1} · </small><Sentence row={row} i={i} selected={current === i} text={row.noi_dung_chuan_hoa} />
          </p>)}
    </article>
  </div>;
}

function DensityMap({ model, current, choose }) {
  const list = useRef(null);
  useLayoutEffect(() => {
    const el = list.current.children[current];
    if (el) list.current.scrollTop = el.offsetTop - list.current.clientHeight / 2;
  }, [current]);
  return <div ref={list} className="density-map" role="group" aria-label="Dải màu theo câu"
    onClick={e => { if (e.target.dataset.index) choose(Number(e.target.dataset.index)); }}>
    {model.sentences.map(({ row, i }) => <button key={row.thu_tu_doan} data-index={i}
      title={describe(row)} aria-label={'Đi đến ' + describe(row)} aria-pressed={current === i}
      className={level(row)} tabIndex={current === i ? 0 : -1} onKeyDown={rove} />)}
  </div>;
}

function Splitter({ width, resize }) {
  function move(e) {
    if (!e.currentTarget.hasPointerCapture(e.pointerId)) return;
    const box = e.currentTarget.parentElement.getBoundingClientRect();
    resize(Math.round((box.right - e.clientX) / box.width * 100));
  }
  return <div className="reader-splitter" role="separator" tabIndex={0} aria-orientation="vertical"
    aria-label="Chiều rộng bảng nguồn" aria-valuemin={24} aria-valuemax={45} aria-valuenow={width} aria-valuetext={width + '%'}
    onPointerDown={e => { if (e.button === 0) e.currentTarget.setPointerCapture(e.pointerId); }}
    onPointerMove={move} onKeyDown={e => {
      const next = { Home: 24, End: 45, ArrowLeft: width + 2, ArrowRight: width - 2 }[e.key];
      if (next != null) { e.preventDefault(); resize(next); }
    }} />;
}

export default function Reader({ data }) {
  const model = useMemo(() => indexDocument(data), [data]);
  const [tab, setTab] = useState(0);
  const [current, setCurrent] = useState(model.first);
  const sentence = model.sentences[current];
  const [pair, setPair] = useState(null);
  const match = pair || sentence?.best || sentence?.row.matches[0];
  const [showSize, setShowSize] = useState(false);
  const sizeButton = useRef(null);
  const [font, setFont] = useState(20);
  const [width, setWidth] = useState(32);
  const [long, setLong] = useState(false);
  const [focus, setFocus] = useState(false);
  const [original, setOriginal] = useState(false);
  const [outline, setOutline] = useState(false);
  const [filters, setFilters] = useState(defaultFilters);
  const [expanded, setExpanded] = useState(false);
  const [group, setGroup] = useState(0);
  const [mobile, setMobile] = useState(narrowScreen.matches);
  const [sheet, setSheet] = useState(false);
  const paper = useRef(null);
  const pending = useRef(null);
  const position = useRef(null);
  const beforeFocus = useRef(null);
  const listButton = useRef(null);
  const root = useRef(null);
  const s = data.summary;
  const id = data.ma_lan_kiem_tra;
  const isReading = tab === 0;
  const full = isReading && focus;
  const continuous = isReading && long;

  function active() {
    return paper.current?.querySelector('.sentence[aria-pressed=true]');
  }
  function savePosition() {
    position.current = { top: paper.current?.scrollTop || 0, y: window.scrollY, width: innerWidth, height: innerHeight };
  }
  function toggleFocus() {
    if (!focus) {
      savePosition();
      beforeFocus.current = { ...position.current, current, font, long, original };
    } else {
      const prior = beforeFocus.current;
      if (prior && prior.current === current && prior.font === font && prior.long === long && prior.original === original) {
        position.current = prior;
        pending.current = 'restore';
      }
    }
    setFocus(!focus);
  }
  function changeTab(index) {
    if (index === tab) return;
    if (isReading) savePosition();
    setOutline(false);
    pending.current = index === 0 ? 'restore' : 'top';
    setTab(index);
  }
  function choose(index, selectedPair, inPaper = false) {
    if (!model.sentences[index]) return;
    pending.current = inPaper && !focus ? 'stay' : 'reveal';
    setCurrent(index);
    setPair(selectedPair || null);
    setTab(0);
    setOriginal(false);
    setFocus(false);
    setOutline(false);
    setSheet(mobile);
    // Re-selecting the same sentence may not cause a React commit.
    if (isReading && index === current && !mobile && !original && !focus && !outline) {
      pending.current = null;
      if (!inPaper) reveal(true);
    }
  }
  function related(source) {
    const first = model.bySource.get(source)?.[0];
    if (first == null) return;
    setFilters({ ...defaultFilters, source });
    setSheet(false);
    setOriginal(false);
    setTab(0);
    setOutline(true);
    setCurrent(first);
    setPair(model.sentences[first].pairs.get(source));
    pending.current = 'list';
  }
  function reveal(giveFocus) {
    const el = active();
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const bounds = paper.current.getBoundingClientRect();
    const top = long ? root.current.querySelector('.paper-tools').getBoundingClientRect().bottom : bounds.top;
    const bottom = long ? window.innerHeight : bounds.bottom;
    if (rect.bottom < top + 2 || rect.top > bottom - 2 || (rect.height <= bottom - top && (rect.top < top || rect.bottom > bottom))) {
      const delta = rect.top - top - Math.max(0, (bottom - top - rect.height) / 3);
      if (long) window.scrollBy(0, delta);
      else paper.current.scrollTop += delta;
    }
    if (giveFocus) el.focus({ preventScroll: true });
  }
  function closeSheet() {
    pending.current = 'close';
    setSheet(false);
  }
  useLayoutEffect(() => {
    const task = pending.current;
    pending.current = null;
    if (task === 'top') window.scrollTo(0, 0);
    if (task === 'restore' || task === 'close') {
      if (position.current && paper.current) {
        if (position.current.width === innerWidth && position.current.height === innerHeight) {
          window.scrollTo(0, position.current.y);
          paper.current.scrollTop = position.current.top;
        } else reveal(false);
      }
      if (task === 'close') active()?.focus({ preventScroll: true });
    }
    if (task === 'stay' && sheet) savePosition();
    if (task === 'list' || task === 'reveal') {
      if (task === 'reveal' && !long) window.scrollTo(0, 0);
      reveal(task === 'reveal' && !sheet);
      if (sheet) savePosition();
      if (task === 'list') root.current.querySelector('.sentence-outline button')?.focus({ preventScroll: true });
    }
  });
  useLayoutEffect(() => {
    if (isReading && !original && !sheet) reveal(false);
  }, [width, font, long, full, expanded, mobile, original]);
  useLayoutEffect(() => {
    // A resize event may precede the media query update on some engines.
    function changeLayout() {
      setMobile(narrowScreen.matches);
      if (!narrowScreen.matches) setSheet(false);
    }
    narrowScreen.addEventListener('change', changeLayout);
    changeLayout();
    return () => narrowScreen.removeEventListener('change', changeLayout);
  }, []);
  useLayoutEffect(() => {
    const resize = () => {
      if (!sheet) reveal(false);
    };
    window.addEventListener('resize', resize);
    return () => window.removeEventListener('resize', resize);
  });
  useEffect(() => {
    function escape(e) {
      if (e.key !== 'Escape' || sheet) return;
      if (outline) {
        setOutline(false);
        listButton.current?.focus({ preventScroll: true });
      } else if (focus) toggleFocus();
    }
    document.addEventListener('keydown', escape);
    return () => document.removeEventListener('keydown', escape);
  }, [outline, sheet, focus, current, font, long, original]);

  const evidence = sentence && <Evidence sentence={sentence} match={match} setMatch={setPair} related={related}
    close={mobile ? closeSheet : null} next={current + 1 < model.sentences.length ? () => choose(current + 1) : null} />;
  const scrollLabel = long ? 'Vừa cửa sổ' : 'Cuộn toàn tài liệu';
  const focusLabel = focus ? 'Thoát tập trung' : 'Tập trung đọc';
  const sourceLabel = original ? 'Bản chuẩn hóa' : 'Bản gốc';
  return <div ref={root} className={'reader' + (isReading ? ' reading' : '') + (full ? ' focused' : '') + (continuous ? ' continuous' : '')}>
    <div className="reader-identity">
      <Link to="/lich-su" title="Chọn lượt trong Lịch sử" aria-label="Chọn lượt trong Lịch sử"><History size={17} /></Link>
      <h1 title={s.ten_tap_tin_dau_vao || undefined}>{s.ten_tap_tin_dau_vao || 'Lượt kiểm tra #' + id}</h1>
      <small>{s.ten_tap_tin_dau_vao && '#' + id + ' · '}{formatCheckTime(s)}</small>
    </div>
    <div className="reader-actions">
      {isReading && <button onClick={() => setLong(!long)} aria-label={scrollLabel} title={scrollLabel}>
        {long ? <Minimize2 size={16} /> : <ScrollText size={16} />}<span>{scrollLabel}</span></button>}
      {!full && <button onClick={() => setExpanded(!expanded)} aria-expanded={expanded} aria-label="Chi tiết chỉ số" title="Chi tiết chỉ số">
        <ChevronDown size={16} /><span>Chi tiết chỉ số</span></button>}
      <Link to={reportPath(id)} className="report-link" aria-label="Xuất báo cáo" title="Xuất báo cáo"><FileText size={16} /><span>Báo cáo</span></Link>
      {isReading && <button className="focus-toggle" aria-label={focusLabel} title={focusLabel} onClick={toggleFocus}>
        {focus ? <X size={16} /> : <Focus size={16} />}<span>{focusLabel}</span></button>}
    </div>
    {!full && <Metrics data={data} expanded={expanded} />}
    <Tabs labels={tabNames} shortLabels={['Đối chiếu', 'Nguồn', 'Phân tích']} name="Kết quả kiểm tra" active={tab} change={changeTab}>
      {tab === 1 && <References data={data} model={model} choose={choose} related={related} />}
      {tab === 2 && <Analysis data={data} model={model} current={current} match={match} choose={choose} group={group} setGroup={setGroup} />}
      {isReading && <div className="reader-layout" style={{ '--source-width': width + '%', '--font-size': font + 'px' }}>
        <div className="paper-column">
          <div className="paper-tools">
            <b>{original ? 'Bản gốc' : 'Bản chuẩn hóa'}</b>
            <button ref={listButton} aria-label="Danh sách câu" title="Danh sách câu" aria-expanded={outline}
              onClick={() => setOutline(!outline)}><List size={17} /><span>Danh sách câu</span></button>
            <button aria-label={sourceLabel} title={sourceLabel} onClick={() => setOriginal(!original)}>{original ? <><span className="tab-full">Bản chuẩn hóa</span><span className="tab-short">Chuẩn hóa</span></> : sourceLabel}</button>
            <button aria-label="Câu trước" title="Câu trước" disabled={!current} onClick={() => choose(current - 1)}><ChevronLeft size={17} /></button>
            <span className="sentence-position">{sentence ? sentence.row.thu_tu_doan + 1 : 0}/{model.sentences.length}</span>
            <button aria-label="Câu sau" title="Câu sau" disabled={current + 1 >= model.sentences.length}
              onClick={() => choose(current + 1)}><ChevronRight size={17} /></button>
            <button className="font-toggle" ref={sizeButton} aria-expanded={showSize} aria-controls="reader-size"
              aria-label={'Cỡ chữ ' + font + ' px'} onClick={() => setShowSize(!showSize)}>Aa</button>
            <div className="reader-font" id="reader-size" data-open={showSize} onKeyDown={event => {
              if (showSize && event.key === 'Escape' && sizeButton.current.offsetWidth) {
                event.stopPropagation();
                setShowSize(false);
                sizeButton.current.focus();
              }
            }}>
              <button aria-label="A− · Giảm cỡ chữ" disabled={font <= 16} onClick={() => setFont(font - 2)}>A−</button>
              <button aria-label="Khôi phục 20 px" title="Khôi phục 20 px" onClick={() => setFont(20)}>{font} px</button>
              <button aria-label="A+ · Tăng cỡ chữ" disabled={font >= 28} onClick={() => setFont(font + 2)}>A+</button>
            </div>
            {sentence && <button className="source-jump" aria-label="Đến nguồn đối chiếu" title="Đến nguồn đối chiếu"
              onClick={() => mobile || focus ? choose(current, match) : root.current.querySelector('.evidence-body')?.focus()}>
              <PanelRight size={16} /></button>}
          </div>
          <div className="paper-area" onKeyDown={event => {
            if (event.key === 'F6' && sentence) {
              event.preventDefault();
              if (mobile || full) choose(current, match);
              else root.current.querySelector('.evidence-body')?.focus();
            }
          }}>
            <Paper data={data} model={model} current={current} original={original} choose={choose} paper={paper} />
            {!original && <DensityMap model={model} current={current} choose={choose} />}
          </div>
          <div className="reader-key">{original ? 'Bản gốc không áp dụng vị trí đánh dấu của bản chuẩn hóa.' :
            <><span>Cao</span><span>Trung bình</span>Không đánh dấu</>}</div>
          {outline && <Outline model={model} current={current} filters={filters} update={setFilters} choose={choose}
            close={() => { setOutline(false); listButton.current.focus({ preventScroll: true }); }} />}
        </div>
        {!full && !mobile && <>
          <Splitter width={width} resize={n => setWidth(Math.max(24, Math.min(45, n)))} />
          <aside className="evidence-panel" aria-label="Nguồn đối chiếu"
            onKeyDown={e => { if (e.key === 'Escape') reveal(true); }}>
            <span className="sr-only" role="status" aria-atomic="true">
              {sentence && describe(sentence.row)}{match && ' · Đoạn ' + match.ma_doan}
            </span>
            {evidence || <Notice>Chưa có câu để đối chiếu.</Notice>}
          </aside>
        </>}
        {mobile && sheet && <SourceSheet onClose={closeSheet}>{evidence}</SourceSheet>}
      </div>}
    </Tabs>
  </div>;
}
