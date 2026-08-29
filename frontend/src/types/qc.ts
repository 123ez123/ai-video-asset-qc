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
  reconstruction_need: 'NONE' | 'OPTIONAL' | 'RECOMMENDED' | 'STRONGLY_RECOMMENDED';
  reconstruction_reason: string;
  reconstruction_pack: ReconstructionPack | Record<string, never>;
  visualizations: Record<string, string>;
  engine_version: string;
  config_version: string;
  timestamp: string;
  cache_hit: boolean;
};

export type ReconstructionPack = {
  analysis_id: string;
  reconstruction_need: string;
  status: 'NOT_STARTED' | 'NOT_NEEDED' | 'COMPLETED' | 'PARTIAL' | 'FAILED' | 'GENERATING';
  engine_version?: string;
  config_version?: string;
  depth_model?: string;
  depth_info?: { kind?: string; model?: string; device?: string; max_side?: number; white_means?: string };
  device?: { id: string; label: string; available: boolean };
  outputs: Record<string, string>;
  errors?: Record<string, string>;
  warnings?: Record<string, string>;
  zip?: string | null;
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

export type VideoDepthJob = {
  job_id: string;
  status: 'RUNNING' | 'DONE' | 'FAILED';
  progress: number;
  message: string;
  filename: string;
  created_at: string;
  completed_at?: string | null;
  error?: string | null;
  meta: Record<string, number | string>;
};
