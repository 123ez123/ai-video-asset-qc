import { AlertTriangle, CheckCircle2, CircleSlash, Copy, Download, Info, Wand2 } from 'lucide-react';
import { useState } from 'react';
import { generatePack, getAnalysis, packZipUrl } from '../lib/api';
import { savePackToFolder } from '../lib/saveFolder';
import type { AnalysisResult, MetricResult, ReconstructionPack } from '../types/qc';
import { statusLabel } from '../lib/labels';

function metricIcon(metric: MetricResult) {
  if (metric.status === 'PASS') return <CheckCircle2 size={16} />;
  if (metric.status === 'NA') return <CircleSlash size={16} />;
  return <AlertTriangle size={16} />;
}

export function ResultPanel({ result, onResultUpdate, onPreviewPack }: { result?: AnalysisResult; onResultUpdate?: (result: AnalysisResult) => void; onPreviewPack?: (view: string) => void }) {
  const [generating, setGenerating] = useState(false);
  const [copyState, setCopyState] = useState('');
  const [saveState, setSaveState] = useState('');
  if (!result) {
    return (
      <aside className="panel muted">
        <Info size={22} />
        <p>上传图片后，这里会显示总分、主要风险和处理建议。</p>
      </aside>
    );
  }
  const pack = result.reconstruction_pack as ReconstructionPack | undefined;
  const packStatus = pack?.status || (result.reconstruction_need === 'NONE' ? 'NOT_NEEDED' : 'NOT_STARTED');
  const depthIsAi = pack?.depth_info?.kind === 'ai_relative_depth';
  async function handleGenerate() {
    setGenerating(true);
    try {
      await generatePack(result!.analysis_id);
      onResultUpdate?.(await getAnalysis(result!.analysis_id));
    } finally {
      setGenerating(false);
    }
  }
  async function copyAsset(url?: string) {
    if (!url) return;
    try {
      const res = await fetch(url);
      const blob = await res.blob();
      if (navigator.clipboard && 'write' in navigator.clipboard && window.ClipboardItem) {
        await navigator.clipboard.write([new ClipboardItem({ [blob.type]: blob })]);
        setCopyState('已复制图片');
      } else if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(`${location.origin}${url}`);
        setCopyState('已复制图片地址');
      } else {
        setCopyState('当前浏览器不支持复制');
      }
    } catch {
      setCopyState('复制失败，请使用下载');
    }
  }
  async function handleSaveFolder() {
    if (!result) return;
    setSaveState('正在保存');
    try {
      await savePackToFolder(result);
      setSaveState('已保存到文件夹');
    } catch (err) {
      setSaveState(err instanceof Error ? err.message : String(err));
    }
  }
  return (
    <aside className="panel">
      <div className="result-head">
        <span className={`pill ${result.status.toLowerCase()}`}>{statusLabel(result.status)}</span>
        <h2>{result.original_filename}</h2>
        <strong>{result.overall_score} / 100</strong>
        <small>{result.image.width} x {result.image.height} · {result.engine_version}{result.cache_hit ? ' · cache' : ''}</small>
        {result.risks.length > 0 && <div className="critical">严重问题：已触发硬性不通过规则</div>}
      </div>
      <div className="categories">
        {Object.entries(result.categories).map(([k, v]) => (
          <div key={k}>
            <span>{k}</span>
            <b>{v}</b>
          </div>
        ))}
      </div>
      <h3>主要风险</h3>
      <ol className="risks">
        {(result.top_risks.length ? result.top_risks : ['未发现明显风险']).map((risk) => <li key={risk}>{risk}</li>)}
      </ol>
      <h3>检测指标</h3>
      <div className="metrics">
        {result.metrics.map((m) => (
          <details key={m.key}>
            <summary className={m.status.toLowerCase()}>
              {metricIcon(m)} <span>{m.label}</span> <b>{m.score === null ? 'N/A' : Math.round(m.score)}</b>
            </summary>
            <p>{m.explanation}</p>
            <small>{m.evidence}</small>
            <em>{m.recommendation}</em>
          </details>
        ))}
      </div>
      <h3>处理建议</h3>
      <ul className="recommendations">
        {(result.recommendations.length ? result.recommendations : ['当前没有需要优先处理的问题。']).map((r) => <li key={r}>{r}</li>)}
      </ul>
      {result.reconstruction_need !== 'NONE' && (
        <section className="reconstruction">
          <h3>建议操作</h3>
          <p>{result.reconstruction_reason}</p>
          {packStatus === 'NOT_STARTED' && (
            <button onClick={handleGenerate} disabled={generating}>
              <Wand2 size={16} /> {generating ? '生成中' : '生成重建辅助图'}
            </button>
          )}
          {(packStatus === 'COMPLETED' || packStatus === 'PARTIAL') && pack?.outputs && (
            <details open>
              <summary><span>重建参考图</span><b>{statusLabel(packStatus)}</b></summary>
              <div className="pack-grid">
                {[
                  ['flat', '平涂'],
                  ['line_clean', '线稿'],
                  ['depth', depthIsAi ? 'AI 深度' : '明暗参考'],
                  ['clay', '白模参考'],
                ].map(([key, label]) => pack.outputs[key] && (
                  <button key={key} onClick={() => onPreviewPack?.(`recon_${key}`)}>{label}</button>
                ))}
              </div>
              <small>{depthIsAi ? `深度模型：${pack.depth_info?.model} · ${pack.depth_info?.device}` : '当前使用本地明暗参考，未生成 AI 真深度。'}</small>
              <div className="pack-actions">
                <button onClick={handleSaveFolder}><Download size={14} /> 保存到文件夹</button>
                <button onClick={() => copyAsset(pack.outputs.flat || Object.values(pack.outputs)[0])}><Copy size={14} /> 复制图片</button>
              </div>
              <details className="secondary-downloads">
                <summary><span>单张下载 / 备用 ZIP</span></summary>
                <div>
                  {Object.entries(pack.outputs).map(([key, url]) => (
                    <a key={key} href={url} download><Download size={14} /> {downloadLabel(key)}</a>
                  ))}
                  <a href={packZipUrl(result.analysis_id)}><Download size={14} /> 备用 ZIP</a>
                </div>
              </details>
              {saveState && <small>{saveState}</small>}
              {copyState && <small>{copyState}</small>}
              {pack.warnings?.depth && <small>{pack.warnings.depth}</small>}
              {pack.errors && Object.keys(pack.errors).length > 0 && <small>部分生成失败：{Object.values(pack.errors).join('；')}</small>}
            </details>
          )}
          {packStatus === 'FAILED' && <div className="error">重建辅助图生成失败，请查看后端错误。</div>}
        </section>
      )}
    </aside>
  );
}

function downloadLabel(key: string) {
  return { flat: '下载平涂', line_clean: '下载线稿', depth: '下载深度图', clay: '下载白模参考' }[key] || `下载 ${key}`;
}
