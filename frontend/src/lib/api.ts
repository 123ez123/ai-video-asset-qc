import type { AnalysisResult, BatchResponse, ReconstructionPack, VideoDepthJob } from '../types/qc';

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

export async function getAnalysis(id: string): Promise<AnalysisResult> {
  const res = await fetch(`/api/analysis/${id}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function generatePack(id: string): Promise<ReconstructionPack> {
  const res = await fetch(`/api/reconstruction/${id}`, { method: 'POST' });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function startPackBatch(batchId: string) {
  const res = await fetch('/api/reconstruction/batch', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ batch_id: batchId }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json() as Promise<{ job_id: string; total: number; status: string }>;
}

export async function getPackBatch(jobId: string) {
  const res = await fetch(`/api/reconstruction/batch/${jobId}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json() as Promise<{ job_id: string; total: number; completed: number; failed: number; status: string }>;
}

export function exportUrl(batchId: string, format: 'csv' | 'json' | 'html') {
  return `/api/export/${batchId}?format=${format}`;
}

export function packZipUrl(id: string) {
  return `/api/reconstruction/${id}/zip`;
}

export function packBatchZipUrl(jobId: string) {
  return `/api/reconstruction/batch/${jobId}/zip`;
}

export async function startVideoDepth(file: File): Promise<{ job_id: string; status: string }> {
  const form = new FormData();
  form.append('file', file);
  form.append('target_fps', '12');
  form.append('max_len', '96');
  form.append('max_res', '768');
  const res = await fetch('/api/video-depth', { method: 'POST', body: form });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function getVideoDepth(jobId: string): Promise<VideoDepthJob> {
  const res = await fetch(`/api/video-depth/${jobId}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export function videoDepthDownloadUrl(jobId: string) {
  return `/api/video-depth/${jobId}/download`;
}
