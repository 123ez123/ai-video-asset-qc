import { CheckCircle2, Download, FileVideo, Loader2, Play, UploadCloud } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { getVideoDepth, startVideoDepth, videoDepthDownloadUrl } from '../lib/api';
import type { VideoDepthJob } from '../types/qc';

export function VideoDepthPanel() {
  const [file, setFile] = useState<File | null>(null);
  const [jobId, setJobId] = useState('');
  const [job, setJob] = useState<VideoDepthJob | null>(null);
  const [drag, setDrag] = useState(false);
  const [error, setError] = useState('');
  const inputRef = useRef<HTMLInputElement>(null);

  function choose(next: FileList | null) {
    const picked = next?.[0];
    if (!picked) return;
    setFile(picked);
    setJob(null);
    setJobId('');
    setError('');
  }

  async function run() {
    if (!file) return;
    setError('');
    setJob({ job_id: '', status: 'RUNNING', progress: 1, message: '上传视频', filename: file.name, created_at: '', meta: {} });
    try {
      const created = await startVideoDepth(file);
      setJobId(created.job_id);
    } catch (err) {
      setJob(null);
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  useEffect(() => {
    if (!jobId) return;
    const timer = window.setInterval(async () => {
      try {
        const next = await getVideoDepth(jobId);
        setJob(next);
        if (next.status !== 'RUNNING') window.clearInterval(timer);
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err));
        window.clearInterval(timer);
      }
    }, 1200);
    return () => window.clearInterval(timer);
  }, [jobId]);

  const running = job?.status === 'RUNNING';

  return (
    <section className="video-depth">
      <div className="section-head">
        <h3>视频转深度</h3>
        <small>Win/NVIDIA 优先</small>
      </div>
      <div
        className={`video-drop ${drag || file ? 'active' : ''}`}
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDrag(true);
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDrag(false);
          choose(e.dataTransfer.files);
        }}
      >
        {file ? <FileVideo size={26} /> : <UploadCloud size={26} />}
        <span>{file ? file.name : '拖入一个视频'}</span>
      </div>
      <input ref={inputRef} type="file" accept="video/mp4,video/quicktime,video/webm,video/*" hidden onChange={(e) => choose(e.target.files)} />
      {job && (
        <div className="progress video-progress">
          <span style={{ width: `${job.progress || 1}%` }} />
          <b>{job.message}</b>
        </div>
      )}
      <div className="video-actions">
        <button onClick={run} disabled={!file || running}>
          {running ? <Loader2 size={16} className="spin" /> : <Play size={16} />}
          {running ? '生成中' : '生成深度视频'}
        </button>
        {job?.status === 'DONE' && jobId && (
          <a href={videoDepthDownloadUrl(jobId)}>
            <Download size={16} /> 下载 MP4
          </a>
        )}
      </div>
      {job?.status === 'DONE' && (
        <p className="video-note">
          <CheckCircle2 size={15} /> 已输出 {job.meta.processed_frames || '-'} 帧黑白深度视频
        </p>
      )}
      {(error || job?.status === 'FAILED') && <div className="error">{error || job?.error}</div>}
    </section>
  );
}
