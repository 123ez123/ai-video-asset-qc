import { Download, Settings2 } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { BatchTable } from './components/BatchTable';
import { DropZone } from './components/DropZone';
import { ImageViewer } from './components/ImageViewer';
import { ResultPanel } from './components/ResultPanel';
import { exportUrl, getBatch, startBatch, uploadMaster } from './lib/api';
import { commonIssues, statusCounts } from './lib/summary';
import type { AnalysisResult } from './types/qc';
import { statusLabel } from './lib/labels';
import './styles.css';

type SortKey = 'overall_score' | 'status' | 'noise_sigma' | 'high_frequency' | 'edge_halo' | 'white_balance' | 'contrast' | 'exposure';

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

  return (
    <main>
      <div className="layout">
        <div className="left">
          <DropZone files={files} master={master} running={running} onFiles={setFiles} onMaster={setMaster} onAnalyze={analyze} />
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
          <button className="settings" onClick={() => setSettingsOpen((v) => !v)}><Settings2 size={16} /> 质检参数</button>
          {settingsOpen && <Calibration />}
        </div>
        <div className="center">
          <ImageViewer result={selected} />
          <BatchTable results={results} selectedId={selected?.analysis_id} onSelect={setSelected} sort={sort} onSort={setSort} filter={filter} onFilter={setFilter} />
        </div>
        <ResultPanel result={selected} />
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
