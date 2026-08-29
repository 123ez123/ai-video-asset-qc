# AI Video Asset QC

本项目是本地运行的 AI 视频图片资产自动 QC 工具。第一版不调用 GPT、Claude、Gemini 等付费视觉 API，后端用 FastAPI + OpenCV + NumPy，前端用 React + TypeScript。

## 项目结构

- `backend/app/qc/`：9 个质检指标，包含 8 个主指标和 Temporal Stability 实验指标。
- `backend/app/services/`：图片保存、缓存、批量队列、报告导出。
- `backend/app/api/`：单图分析、批量分析、Master、可视化、导出、Calibration API。
- `backend/qc_config.yaml`：权重、阈值、Critical Rules、配置版本。
- `frontend/src/`：深色工作台、图片查看器、批量表格、导出入口、QC Calibration。

## 启动方法

后端：

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

前端：

```bash
cd frontend
npm install
npm run dev
```

打开 `http://localhost:5173`。

如果本机 `8000` 被别的服务占用，可以这样指定后端代理：

```bash
cd frontend
VITE_API_TARGET=http://127.0.0.1:8010 npm run dev -- --port 5174
```

一键 Docker：

```bash
docker compose up --build
```

## 算法说明

- Flat Area Noise：低梯度区域 mask + 高斯残差均值；raw 越高越脏，按 `flat_noise_bad` 归一化。
- Noise Sigma：亮度中值滤波残差 MAD；raw 越高整体噪声越强。
- High Frequency Density：Laplacian 高频能量，排除强结构边缘后统计；用于发现假毛孔、碎纹理。
- Edge Halo：强边缘邻域中的高通残差；用于检测超分、锐化、ringing。
- BRISQUE：V0.1 不捆绑模型文件，本机无 OpenCV QualityBRISQUE 时使用低权重 fallback，并在 evidence 里标注原因。
- White Balance：无 Master 时分析低饱和中性区域；有 Master 时比较温度/色调偏差。
- Contrast：无 Master 时用 P5/P50/P95、RMS、local contrast；有 Master 时比较 RMS contrast delta。
- Exposure：无 Master 时分析 P5/P50/P95、mean 和 clipping；有 Master 时输出 EV delta。
- Temporal Stability：实验指标，通过亚像素位移、微缩放、微旋转模拟视频运动，统计高频帧间差异。

已知限制：V0.1 分数用于风险排序，不代表绝对审美质量；BRISQUE 为可选辅助项；阈值需要用真实 Seedance/Veo/Kling 结果继续校准。

## 测试

```bash
cd backend
PYTHONPATH=$PWD pytest -q

cd ../frontend
npm run test
npm run build
PLAYWRIGHT_BASE_URL=http://127.0.0.1:5173 npm run test:e2e
```
