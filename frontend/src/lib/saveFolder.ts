import type { AnalysisResult, ReconstructionPack } from '../types/qc';

type WritableFileHandle = {
  createWritable: () => Promise<{ write: (data: Blob) => Promise<void>; close: () => Promise<void> }>;
};

type WritableDirectoryHandle = {
  getDirectoryHandle: (name: string, options?: { create?: boolean }) => Promise<WritableDirectoryHandle>;
  getFileHandle: (name: string, options?: { create?: boolean }) => Promise<WritableFileHandle>;
};

declare global {
  interface Window {
    showDirectoryPicker?: () => Promise<WritableDirectoryHandle>;
  }
}

const assetNames: Record<string, string> = {
  original: 'original.png',
  flat: 'flat.png',
  line_clean: 'line_clean.png',
  depth: 'depth.png',
  clay: 'clay.png',
  qc: 'qc.json',
};

export function canSaveFolder() {
  return typeof window.showDirectoryPicker === 'function';
}

export async function savePackToFolder(result: AnalysisResult) {
  const root = await pickWritableFolder();
  await writePackFolder(root, result);
}

export async function saveBatchPacksToFolder(results: AnalysisResult[]) {
  const root = await pickWritableFolder();
  const ready = results.filter((item) => {
    const pack = item.reconstruction_pack as ReconstructionPack | undefined;
    return pack?.status === 'COMPLETED' || pack?.status === 'PARTIAL';
  });
  for (const result of ready) {
    await writePackFolder(root, result);
  }
  return ready.length;
}

async function pickWritableFolder() {
  if (!window.showDirectoryPicker) {
    throw new Error('当前浏览器不支持直接保存文件夹，请用 Chrome 或 Edge 打开。');
  }
  return window.showDirectoryPicker();
}

async function writePackFolder(root: WritableDirectoryHandle, result: AnalysisResult) {
  const pack = result.reconstruction_pack as ReconstructionPack | undefined;
  if (!pack?.outputs) throw new Error('这张图还没有生成重建辅助图。');
  const folder = await root.getDirectoryHandle(safeName(result.original_filename.replace(/\.[^.]+$/, '') || result.analysis_id), { create: true });
  const files: Record<string, string> = {
    original: `/api/reconstruction/${result.analysis_id}/asset/original`,
    ...pack.outputs,
    qc: `/api/reconstruction/${result.analysis_id}/asset/qc`,
  };
  for (const [key, url] of Object.entries(files)) {
    await writeUrlToFolder(folder, assetNames[key] || `${safeName(key)}.png`, url);
  }
}

async function writeUrlToFolder(folder: WritableDirectoryHandle, filename: string, url: string) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`保存失败：${filename}`);
  const blob = await res.blob();
  const fileHandle = await folder.getFileHandle(filename, { create: true });
  const writable = await fileHandle.createWritable();
  await writable.write(blob);
  await writable.close();
}

function safeName(name: string) {
  // Windows 不允许这些字符做文件夹名；这里统一替换，Mac/Windows 都能直接打开。
  return name.replace(/[<>:"/\\|?*\x00-\x1F]/g, '_').trim() || 'asset';
}
