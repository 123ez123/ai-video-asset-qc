import { Maximize, MoveHorizontal } from 'lucide-react';
import { useMemo, useState } from 'react';
import type { AnalysisResult } from '../types/qc';

const views = [
  ['original', '原图'],
  ['flat_noise', '噪声热力图'],
  ['high_frequency', '碎纹理图'],
  ['edge_halo', '光晕图'],
  ['luminance', '亮度图'],
  ['rgb_channels', 'RGB 通道'],
  ['reference', '参考图'],
  ['difference', '与参考差异'],
] as const;

export function ImageViewer({ result }: { result?: AnalysisResult }) {
  const [view, setView] = useState('original');
  const [zoom, setZoom] = useState('fit');
  const available = useMemo(() => views.filter(([key]) => result?.visualizations[key]), [result]);
  const src = result?.visualizations[view] || result?.visualizations.original;
  const zoomClass = zoom === 'fit' ? 'fit' : `z${zoom}`;

  return (
    <section className="viewer">
      <div className="viewer-top">
        <div className="segmented">
          {available.map(([key, label]) => (
            <button key={key} className={view === key ? 'active' : ''} onClick={() => setView(key)}>
              {label}
            </button>
          ))}
        </div>
        <div className="zoom">
          <Maximize size={16} />
          {['fit', '100', '200', '400'].map((z) => (
            <button key={z} className={zoom === z ? 'active' : ''} onClick={() => setZoom(z)}>
              {z === 'fit' ? '适应' : `${z}%`}
            </button>
          ))}
        </div>
      </div>
      <div className="canvas">
        {src ? (
          <>
            {view !== 'original' && <div className="legend"><span />低风险 <b />高风险</div>}
            <img className={zoomClass} src={src} alt={view} draggable={false} />
          </>
        ) : (
          <div className="empty">
            <MoveHorizontal size={34} />
            <span>等待分析结果</span>
          </div>
        )}
      </div>
    </section>
  );
}
