import { AlertTriangle, CheckCircle2, CircleSlash, Info } from 'lucide-react';
import type { AnalysisResult, MetricResult } from '../types/qc';
import { statusLabel } from '../lib/labels';

function metricIcon(metric: MetricResult) {
  if (metric.status === 'PASS') return <CheckCircle2 size={16} />;
  if (metric.status === 'NA') return <CircleSlash size={16} />;
  return <AlertTriangle size={16} />;
}

export function ResultPanel({ result }: { result?: AnalysisResult }) {
  if (!result) {
    return (
      <aside className="panel muted">
        <Info size={22} />
        <p>上传图片后，这里会显示总分、主要风险和处理建议。</p>
      </aside>
    );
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
    </aside>
  );
}
