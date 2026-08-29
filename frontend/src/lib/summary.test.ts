import { describe, expect, it } from 'vitest';
import { commonIssues, statusCounts } from './summary';
import type { AnalysisResult } from '../types/qc';

function item(status: AnalysisResult['status'], metricStatus: 'PASS' | 'WARNING' | 'FAIL'): AnalysisResult {
  return {
    analysis_id: Math.random().toString(),
    image_hash: 'h',
    original_filename: 'a.png',
    image: { width: 1, height: 1, color_space: 'sRGB' },
    master: { enabled: false },
    scores: {},
    raw_metrics: {},
    metrics: [{ key: 'high_frequency', label: '高频碎纹理', raw: 1, score: 50, status: metricStatus, explanation: '', evidence: '', recommendation: '' }],
    categories: {},
    overall_score: 50,
    status,
    risks: [],
    top_risks: [],
    recommendations: [],
    reconstruction_need: 'NONE',
    reconstruction_reason: '',
    reconstruction_pack: {},
    visualizations: {},
    engine_version: '0.1.2',
    config_version: '0.1.2-delivery',
    timestamp: '',
    cache_hit: false,
  };
}

describe('summary helpers', () => {
  it('counts statuses', () => {
    expect(statusCounts([item('PASS', 'PASS'), item('FAIL', 'FAIL'), item('FAIL', 'WARNING')])).toEqual({ PASS: 1, REVIEW: 0, FAIL: 2 });
  });

  it('sorts common issues', () => {
    expect(commonIssues([item('FAIL', 'FAIL'), item('REVIEW', 'WARNING')])[0]).toEqual(['高频碎纹理', 2]);
  });
});
