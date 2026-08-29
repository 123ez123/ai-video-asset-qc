import { Download, Settings2 } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { BatchTable } from './components/BatchTable';
import { DropZone } from './components/DropZone';
import { ImageViewer } from './components/ImageViewer';
import { ResultPanel } from './components/ResultPanel';
import { VideoDepthPanel } from './components/VideoDepthPanel';
import { exportUrl, getBatch, getPackBatch, packBatchZipUrl, startBatch, startPackBatch, uploadMaster } from './lib/api';
import { saveBatchPacksToFolder } from './lib/saveFolder';
import { commonIssues, statusCounts } from './lib/summary';
import type { AnalysisResult } from './types/qc';
import { statusLabel } from './lib/labels';
import './styles.css';

type SortKey = 'overall_score' | 'status' | 'noise_sigma' | 'high_frequency' | 'edge_halo' | 'white_balance' | 'contrast' | 'exposure' | 'reconstruction_need';

export default function App() {
  const [files, setFiles] = useState<File[]>([]);
  const [master, setMaster] = useState<File | null>(null);
  const [results, setResults] = useState<AnalysisResult[]>([]);
  const [selected, setSelected] = useState<AnalysisResult | undefined>();
  const [jobId, setJobId] = useState('');
  const [total, setTotal] = useState(0);
  const [completed, setCompleted] = useState(0);
  const [running, setRunning] = useState(false);
  const [sort, setSort] = useState<SortKey>('overall_score');
  const [filter, setFilter] = useState('ALL');
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [error, setError] = useState('');
  const [activeView, setActiveView] = useState('original');
  const [packJobId, setPackJobId] = useState('');
  const [packTotal, setPackTotal] = useState(0);
  const [packDone, setPackDone] = useState(0);
  const [packRunning, setPackRunning] = useState(false);
  const [folderState, setFolderState] = useState('');
  const sceneId = useMemo(() => `ui-${crypto.randomUUID()}`, []);
  const counts = statusCounts(results);
  const issues = commonIssues(results);

  async function analyze() {
    try {
      setError('');
      setRunning(true);
      setResults([]);
      setSelected(undefined);
      setCompleted(0);
      if (master) await uploadMaster(master, sceneId);
      const batch = await startBatch(files, sceneId);
      setJobId(batch.job_id);
      setTotal(batch.total);
    } catch (err) {
      setRunning(false);
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  useEffect(() => {
    if (!jobId || !running) return;
    const timer = window.setInterval(async () => {
      const status = await getBatch(jobId);
      setCompleted(status.completed);
      const next = status.results || [];
      setResults(next);
      setSelected((old) => old || next[0]);
      if (status.status === 'DONE') {
        setRunning(false);
        window.clearInterval(timer);
      }
    }, 900);
    return () => window.clearInterval(timer);
  }, [jobId, running]);

  useEffect(() => {
    if (!packJobId || !packRunning) return;
    const timer = window.setInterval(async () => {
      const status = await getPackBatch(packJobId);
      setPackDone(status.completed);
      if (jobId) {
        const refreshed = await getBatch(jobId);
        const next = refreshed.results || [];
        setResults(next);
        setSelected((old) => next.find((r) => r.analysis_id === old?.analysis_id) || old);
      }
      if (status.status === 'DONE') {
        setPackRunning(false);
        window.clearInterval(timer);
      }
    }, 900);
    return () => window.clearInterval(timer);
  }, [packJobId, packRunning, jobId]);

  const packViews = useMemo(() => {
    const pack = selected?.reconstruction_pack as { outputs?: Record<string, string> } | undefined;
    const outputs = pack?.outputs || {};
    return {
      recon_flat: outputs.flat,
      recon_line_clean: outputs.line_clean,
      recon_depth: outputs.depth,
    };
  }, [selected]);

  async function generateNeededPacks() {
    if (!jobId) return;
    setError('');
    setPackRunning(true);
    setPackDone(0);
    try {
      const job = await startPackBatch(jobId);
      setPackJobId(job.job_id);
      setPackTotal(job.total);
      if (job.total === 0) setPackRunning(false);
    } catch (err) {
      setPackRunning(false);
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function saveAllPacks() {
    setFolderState('正在保存');
    try {
      const count = await saveBatchPacksToFolder(results);
      setFolderState(count ? `已保存 ${count} 个文件夹` : '还没有可保存的重建包');
    } catch (err) {
      setFolderState(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <main>
      <div className="layout">
        <div className="left">
          <DropZone files={files} master={master} running={running} onFiles={setFiles} onMaster={setMaster} onAnalyze={analyze} />
          <VideoDepthPanel />
          <section className="stats">
            <div><strong>{results.length || files.length}</strong><span>图片</span></div>
            <div><strong>{counts.PASS}</strong><span>{statusLabel('PASS')}</span></div>
            <div><strong>{counts.REVIEW}</strong><span>{statusLabel('REVIEW')}</span></div>
            <div><strong>{counts.FAIL}</strong><span>{statusLabel('FAIL')}</span></div>
          </section>
          <section className="issues">
            <h3>常见问题</h3>
            {issues.length ? issues.map(([name, count]) => <p key={name}><span>{name}</span><b>{count} 张</b></p>) : <p><span>等待分析</span><b>-</b></p>}
          </section>
          {running && <div className="progress"><span style={{ width: `${total ? (completed / total) * 100 : 0}%` }} /><b>分析中 {completed} / {total}</b></div>}
          {error && <div className="error">{error}</div>}
          {jobId && !running && (
            <section className="exports">
              <a href={exportUrl(jobId, 'csv')}><Download size={16} /> CSV</a>
              <a href={exportUrl(jobId, 'json')}><Download size={16} /> JSON</a>
              <a href={exportUrl(jobId, 'html')}><Download size={16} /> HTML</a>
            </section>
          )}
          {jobId && !running && (
            <section className="exports recon-exports">
              <button onClick={generateNeededPacks} disabled={packRunning}><Download size={16} /> 批量生成重建包</button>
              {packJobId && !packRunning && <button onClick={saveAllPacks}><Download size={16} /> 保存全部到文件夹</button>}
              {packJobId && !packRunning && <a href={packBatchZipUrl(packJobId)}><Download size={16} /> 备用 ZIP</a>}
              {folderState && <small>{folderState}</small>}
            </section>
          )}
          {packRunning && <div className="progress"><span style={{ width: `${packTotal ? (packDone / packTotal) * 100 : 0}%` }} /><b>生成重建包 {packDone} / {packTotal}</b></div>}
          <button className="settings" onClick={() => setSettingsOpen((v) => !v)}><Settings2 size={16} /> 质检参数</button>
          {settingsOpen && <Calibration />}
        </div>
        <div className="center">
          <ImageViewer result={selected} packViews={packViews} activeView={activeView} onViewChange={setActiveView} />
          <BatchTable results={results} selectedId={selected?.analysis_id} onSelect={setSelected} sort={sort} onSort={setSort} filter={filter} onFilter={setFilter} />
        </div>
        <ResultPanel
          result={selected}
          onResultUpdate={(next) => {
            setSelected(next);
            setResults((items) => items.map((item) => item.analysis_id === next.analysis_id ? next : item));
          }}
          onPreviewPack={setActiveView}
        />
      </div>
    </main>
  );
}

function Calibration() {
  const [config, setConfig] = useState('');
  const [saved, setSaved] = useState('');
  useEffect(() => {
    fetch('/api/settings/qc').then((r) => r.json()).then((j) => setConfig(JSON.stringify(j, null, 2)));
  }, []);
  async function save() {
    const res = await fetch('/api/settings/qc', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: config });
    setSaved(res.ok ? '已保存' : '保存失败');
  }
  return (
    <section className="calibration">
      <textarea value={config} onChange={(e) => setConfig(e.target.value)} />
      <button onClick={save}>保存阈值</button>
      <small>{saved}</small>
    </section>
  );
}
