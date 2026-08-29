export type MetricResult = {
  key: string;
  label: string;
  raw: number | null;
  score: number | null;
  status: 'PASS' | 'WARNING' | 'FAIL' | 'NA';
  explanation: string;
  evidence: string;
  recommendation: string;
  visualization?: string | null;
};

export type AnalysisResult = {
  analysis_id: string;
  batch_id?: string | null;
  image_hash: string;
  original_filename: string;
  image: { width: number; height: number; color_space: string; mode?: string; format?: string; has_alpha?: boolean };
  master: { enabled?: boolean; scene_id?: string; master_hash?: string | null; filename?: string | null };
  scores: Record<string, number | null>;
  raw_metrics: Record<string, number | null>;
  metrics: MetricResult[];
  categories: Record<string, number>;
  overall_score: number;
  status: 'PASS' | 'REVIEW' | 'FAIL';
  risks: { type: string; severity: string; message: string }[];
  top_risks: string[];
  recommendations: string[];
  visualizations: Record<string, string>;
  engine_version: string;
  config_version: string;
  timestamp: string;
  cache_hit: boolean;
};

export type BatchResponse = {
  job_id: string;
  total: number;
  completed: number;
  failed: number;
  status: 'RUNNING' | 'DONE';
  analysis_ids: string[];
  errors: { filename: string; error: string }[];
  results?: AnalysisResult[];
};
