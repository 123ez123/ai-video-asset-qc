import type { AnalysisResult } from '../types/qc';
import { statusLabel } from '../lib/labels';

type SortKey = 'overall_score' | 'status' | 'noise_sigma' | 'high_frequency' | 'edge_halo' | 'white_balance' | 'contrast' | 'exposure' | 'reconstruction_need';

export function BatchTable({
  results,
  selectedId,
  onSelect,
  sort,
  onSort,
  filter,
  onFilter,
}: {
  results: AnalysisResult[];
  selectedId?: string;
  onSelect: (r: AnalysisResult) => void;
  sort: SortKey;
  onSort: (s: SortKey) => void;
  filter: string;
  onFilter: (f: string) => void;
}) {
  const order = { FAIL: 0, REVIEW: 1, PASS: 2 };
  const shown = results
    .filter((r) => filter === 'ALL' || r.status === filter)
    .sort((a, b) => {
      if (sort === 'status') return order[a.status] - order[b.status];
      if (sort === 'overall_score') return a.overall_score - b.overall_score;
      if (sort === 'reconstruction_need') return needRank(b.reconstruction_need) - needRank(a.reconstruction_need);
      return Number(a.scores[sort] ?? 101) - Number(b.scores[sort] ?? 101);
    });

  return (
    <section className="batch">
      <div className="batch-actions">
        <div className="segmented">
          {(['ALL', 'PASS', 'REVIEW', 'FAIL'] as const).map((f) => (
            <button key={f} className={filter === f ? 'active' : ''} onClick={() => onFilter(f)}>{statusLabel(f)}</button>
          ))}
        </div>
        <select value={sort} onChange={(e) => onSort(e.target.value as SortKey)}>
          <option value="overall_score">按总分排序</option>
          <option value="status">按不通过优先</option>
          <option value="noise_sigma">按噪声排序</option>
          <option value="high_frequency">按碎纹理排序</option>
          <option value="edge_halo">按光晕排序</option>
          <option value="white_balance">按白平衡排序</option>
          <option value="contrast">按对比度排序</option>
          <option value="exposure">按曝光排序</option>
          <option value="reconstruction_need">按重建建议排序</option>
        </select>
      </div>
      <table>
        <thead><tr><th>文件</th><th>总分</th><th>噪声</th><th>碎纹理</th><th>光晕</th><th>重建建议</th><th>Pack</th><th>状态</th></tr></thead>
        <tbody>
          {shown.map((r) => (
            <tr key={r.analysis_id} className={selectedId === r.analysis_id ? 'selected' : ''} onClick={() => onSelect(r)}>
              <td>{r.original_filename}</td>
              <td>{r.overall_score}</td>
              <td>{score(r, 'noise_sigma')}</td>
              <td>{score(r, 'high_frequency')}</td>
              <td>{score(r, 'edge_halo')}</td>
              <td>{statusLabel(r.reconstruction_need)}</td>
              <td>{statusLabel(packStatus(r))}</td>
              <td><span className={`pill ${r.status.toLowerCase()}`}>{statusLabel(r.status)}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function score(r: AnalysisResult, key: string) {
  const value = r.scores[key];
  return value === null || value === undefined ? 'N/A' : Math.round(value);
}

function needRank(need: string) {
  return { NONE: 0, OPTIONAL: 1, RECOMMENDED: 2, STRONGLY_RECOMMENDED: 3 }[need] || 0;
}

function packStatus(r: AnalysisResult) {
  const pack = r.reconstruction_pack as { status?: string } | undefined;
  return pack?.status || (r.reconstruction_need === 'NONE' ? 'NOT_NEEDED' : 'NOT_STARTED');
}
