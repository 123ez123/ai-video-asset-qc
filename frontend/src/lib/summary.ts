import type { AnalysisResult } from '../types/qc';

export function statusCounts(results: AnalysisResult[]) {
  return results.reduce(
    (acc, r) => {
      acc[r.status] += 1;
      return acc;
    },
    { PASS: 0, REVIEW: 0, FAIL: 0 },
  );
}

export function commonIssues(results: AnalysisResult[]) {
  const counts = new Map<string, number>();
  results.forEach((r) => {
    r.metrics
      .filter((m) => m.status !== 'PASS' && m.status !== 'NA')
      .forEach((m) => counts.set(m.label, (counts.get(m.label) || 0) + 1));
  });
  return [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 3);
}
