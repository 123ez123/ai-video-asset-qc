import { Maximize, MoveHorizontal } from 'lucide-react';
import { useMemo, useState } from 'react';
import type { AnalysisResult, ReconstructionPack } from '../types/qc';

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

export function ImageViewer({ result, packViews = {}, activeView, onViewChange }: { result?: AnalysisResult; packViews?: Record<string, string>; activeView?: string; onViewChange?: (view: string) => void }) {
  const [view, setView] = useState('original');
  const currentView = activeView || view;
  const [zoom, setZoom] = useState('fit');
  const pack = result?.reconstruction_pack as ReconstructionPack | undefined;
  const depthLabel = pack?.depth_info?.kind === 'ai_relative_depth' ? 'AI 深度图' : '明暗参考';
  const packLabels = [
    ['recon_flat', '平涂图'],
    ['recon_line_clean', '线稿图'],
    ['recon_depth', depthLabel],
    ['recon_clay', '白模参考'],
  ] as const;
  const available = useMemo(() => [...views.filter(([key]) => result?.visualizations[key]), ...packLabels.filter(([key]) => packViews[key])], [result, packViews]);
  const src = packViews[currentView] || result?.visualizations[currentView] || result?.visualizations.original;
  const zoomClass = zoom === 'fit' ? 'fit' : `z${zoom}`;

  return (
    <section className="viewer">
      <div className="viewer-top">
        <div className="segmented">
          {available.map(([key, label]) => (
            <button key={key} className={currentView === key ? 'active' : ''} onClick={() => { setView(key); onViewChange?.(key); }}>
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
            {currentView !== 'original' && !currentView.startsWith('recon_') && <div className="legend"><span />低风险 <b />高风险</div>}
            <img className={zoomClass} src={src} alt={currentView} draggable={false} />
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
