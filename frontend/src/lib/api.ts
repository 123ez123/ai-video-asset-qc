import type { AnalysisResult, BatchResponse } from '../types/qc';

export async function uploadMaster(file: File, sceneId = 'default') {
  const form = new FormData();
  form.append('file', file);
  form.append('scene_id', sceneId);
  const res = await fetch('/api/master', { method: 'POST', body: form });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function analyzeOne(file: File, sceneId = 'default'): Promise<AnalysisResult> {
  const form = new FormData();
  form.append('file', file);
  form.append('scene_id', sceneId);
  const res = await fetch('/api/analyze', { method: 'POST', body: form });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function startBatch(files: File[], sceneId = 'default') {
  const form = new FormData();
  files.forEach((f) => form.append('files', f));
  form.append('scene_id', sceneId);
  const res = await fetch('/api/batch', { method: 'POST', body: form });
  if (!res.ok) throw new Error(await res.text());
  return res.json() as Promise<{ job_id: string; total: number; status: string }>;
}

export async function getBatch(jobId: string): Promise<BatchResponse> {
  const res = await fetch(`/api/batch/${jobId}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export function exportUrl(batchId: string, format: 'csv' | 'json' | 'html') {
  return `/api/export/${batchId}?format=${format}`;
}
