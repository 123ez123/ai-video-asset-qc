import { CheckCircle2, FolderOpen, ImagePlus, Play, UploadCloud } from 'lucide-react';
import { useRef, useState } from 'react';

type Props = {
  files: File[];
  master?: File | null;
  running: boolean;
  onFiles: (files: File[]) => void;
  onMaster: (file: File | null) => void;
  onAnalyze: () => void;
};

const imageTypes = ['image/jpeg', 'image/png', 'image/webp'];

export function DropZone({ files, master, running, onFiles, onMaster, onAnalyze }: Props) {
  const [drag, setDrag] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  const folderRef = useRef<HTMLInputElement>(null);
  const masterRef = useRef<HTMLInputElement>(null);

  function collect(list: FileList | null) {
    if (!list) return;
    onFiles([...list].filter((f) => imageTypes.includes(f.type) || /\.(jpe?g|png|webp)$/i.test(f.name)));
  }

  const previewFiles = files.slice(0, 4);

  return (
    <section
      className={`dropzone ${drag ? 'drag' : ''}`}
      onDragOver={(e) => {
        e.preventDefault();
        setDrag(true);
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        collect(e.dataTransfer.files);
      }}
    >
      <div className="brand">
        <span>AI 视频资产质检</span>
        <small>本地 V0.1.2</small>
      </div>
      <div className={`drop-target ${files.length ? 'has-files' : ''}`} onClick={() => fileRef.current?.click()}>
        {files.length ? <CheckCircle2 size={38} /> : <UploadCloud size={38} />}
        <strong>{files.length ? `已导入 ${files.length} 张图片` : '拖拽图片到这里'}</strong>
        <span>{files.length ? '已准备好分析，可以继续添加或直接开始' : '支持 JPG / PNG / WEBP，多图或文件夹'}</span>
      </div>
      <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" multiple hidden onChange={(e) => collect(e.target.files)} />
      <input ref={folderRef} type="file" accept="image/*" multiple hidden {...({ webkitdirectory: '' } as Record<string, string>)} onChange={(e) => collect(e.target.files)} />
      <input ref={masterRef} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={(e) => onMaster(e.target.files?.[0] || null)} />
      <div className="toolbar">
        <button onClick={() => fileRef.current?.click()} title="选择图片">
          <ImagePlus size={17} /> 图片
        </button>
        <button onClick={() => folderRef.current?.click()} title="选择文件夹">
          <FolderOpen size={17} /> 文件夹
        </button>
        <button onClick={() => masterRef.current?.click()} className={master ? 'active' : ''} title="选择 Scene Master">
          <UploadCloud size={17} /> 参考图
        </button>
      </div>
      <div className="file-meta">
        <span>{files.length} 张图片</span>
        <span>{master ? master.name : '场景参考图：可选'}</span>
      </div>
      {files.length > 0 && (
        <div className="selected-files">
          {previewFiles.map((file) => (
            <div key={`${file.name}-${file.size}`}>
              <CheckCircle2 size={14} />
              <span>{file.name}</span>
            </div>
          ))}
          {files.length > previewFiles.length && <small>还有 {files.length - previewFiles.length} 张未显示</small>}
        </div>
      )}
      <button className="analyze" disabled={!files.length || running} onClick={onAnalyze}>
        <Play size={18} /> {running ? '分析中' : files.length ? `开始分析 ${files.length} 张` : '开始分析'}
      </button>
    </section>
  );
}
