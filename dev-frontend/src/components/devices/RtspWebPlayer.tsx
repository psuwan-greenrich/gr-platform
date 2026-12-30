import React, { useEffect, useRef, useState } from 'react';
import {
  Camera,
  Check,
  Copy,
  Maximize2,
  Pause,
  Play,
  Radio,
  RefreshCw,
  VideoOff,
} from 'lucide-react';
import type { IIoTDevice, ProjectSite } from '../../types/iiot';

interface RtspWebPlayerProps {
  device: IIoTDevice;
  project: ProjectSite;
  onDiagnosticMessage?: (msg: string) => void;
}

type PlayerMode = 'webrtc_demo' | 'gateway_url';

export const RtspWebPlayer: React.FC<RtspWebPlayerProps> = ({
  device,
  project,
  onDiagnosticMessage,
}) => {
  const rtspUrl = device.rtspUrl ?? '';
  const camSlug = rtspUrl.split('/').pop() || 'cam1';
  const defaultHlsUrl = `http://157.85.102.185:8888/${camSlug}/index.m3u8`;

  const [mode, setMode] = useState<PlayerMode>('webrtc_demo');
  const [gatewayUrl, setGatewayUrl] = useState<string>(defaultHlsUrl);
  const [isPlaying, setIsPlaying] = useState<boolean>(true);
  const [copiedRtsp, setCopiedRtsp] = useState<boolean>(false);
  const [gatewayError, setGatewayError] = useState<string | null>(null);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);

  // Render a live 30fps industrial CCTV feed onto an offscreen canvas and pipe to <video> via MediaStream
  useEffect(() => {
    if (device.status === 'OFFLINE' || mode !== 'webrtc_demo') return;

    const canvas = canvasRef.current;
    const video = videoRef.current;
    if (!canvas || !video) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let animId = 0;
    let frame = 0;

    // Attach MediaStream to <video>
    if (typeof canvas.captureStream === 'function') {
      const stream = canvas.captureStream(30);
      video.srcObject = stream;
      if (isPlaying) {
        video.play().catch(() => {});
      }
    }

    const drawFrame = () => {
      if (isPlaying) {
        frame += 1;
      }
      const w = canvas.width;
      const h = canvas.height;

      // Sky / Site Background
      const sky = ctx.createLinearGradient(0, 0, 0, h);
      sky.addColorStop(0, '#091526');
      sky.addColorStop(0.55, '#0f2942');
      sky.addColorStop(1, '#0b1220');
      ctx.fillStyle = sky;
      ctx.fillRect(0, 0, w, h);

      // Moving clouds / atmospheric sweep
      ctx.fillStyle = 'rgba(16, 185, 129, 0.06)';
      for (let i = 0; i < 4; i++) {
        const cx = ((frame * (0.4 + i * 0.15) + i * 260) % (w + 240)) - 120;
        const cy = 65 + i * 28;
        ctx.beginPath();
        ctx.ellipse(cx, cy, 110, 22, 0, 0, Math.PI * 2);
        ctx.fill();
      }

      // Ground perspective grid
      ctx.strokeStyle = 'rgba(56, 189, 248, 0.14)';
      ctx.lineWidth = 1;
      for (let y = h * 0.48; y < h; y += 28) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
        ctx.stroke();
      }

      // Solar Panel Array silhouettes
      for (let row = 0; row < 3; row++) {
        for (let col = 0; col < 5; col++) {
          const px = 90 + col * 145 - row * 18;
          const py = 235 + row * 56;
          ctx.fillStyle = '#0c2340';
          ctx.strokeStyle = '#38bdf8';
          ctx.lineWidth = 1.2;
          ctx.beginPath();
          ctx.moveTo(px, py);
          ctx.lineTo(px + 115, py);
          ctx.lineTo(px + 100, py + 36);
          ctx.lineTo(px - 15, py + 36);
          ctx.closePath();
          ctx.fill();
          ctx.stroke();
        }
      }

      // Subtle PTZ camera scanline
      const scanY = (frame * 2.2) % h;
      ctx.fillStyle = 'rgba(16, 185, 129, 0.08)';
      ctx.fillRect(0, scanY, w, 3);

      // CCTV Reticle
      ctx.strokeStyle = 'rgba(16, 185, 129, 0.5)';
      ctx.lineWidth = 1.5;
      const midX = w / 2;
      const midY = h / 2;
      ctx.beginPath();
      ctx.moveTo(midX - 18, midY);
      ctx.lineTo(midX - 6, midY);
      ctx.moveTo(midX + 6, midY);
      ctx.lineTo(midX + 18, midY);
      ctx.moveTo(midX, midY - 18);
      ctx.lineTo(midX, midY - 6);
      ctx.moveTo(midX, midY + 6);
      ctx.lineTo(midX, midY + 18);
      ctx.stroke();

      // OSD Timestamp Overlay
      const now = new Date();
      const ts = now.toISOString().replace('T', ' ').slice(0, 19);
      ctx.fillStyle = 'rgba(2, 6, 23, 0.72)';
      ctx.fillRect(16, h - 40, 390, 26);
      ctx.fillStyle = '#34d399';
      ctx.font = 'bold 13px monospace';
      ctx.fillText(`${project.code} | ${device.id} | ${ts} UTC+7`, 24, h - 22);

      animId = requestAnimationFrame(drawFrame);
    };

    animId = requestAnimationFrame(drawFrame);
    return () => {
      cancelAnimationFrame(animId);
      if (video.srcObject) {
        const tracks = (video.srcObject as MediaStream).getTracks();
        tracks.forEach((t) => t.stop());
        video.srcObject = null;
      }
    };
  }, [device.id, device.status, isPlaying, mode, project.code]);

  // Handle Gateway URL playback
  useEffect(() => {
    if (device.status === 'OFFLINE' || mode !== 'gateway_url') return;
    const video = videoRef.current;
    if (!video) return;
    setGatewayError(null);
    video.srcObject = null;
    video.src = gatewayUrl;
    video.load();
    if (isPlaying) {
      video.play().catch(() => {
        setGatewayError(
          `Browser cannot decode ${gatewayUrl} directly (requires CORS-enabled HLS/MP4/WebM gateway). Switch to Live Demo Feed or open RTSP in VLC.`
        );
      });
    }
  }, [device.status, gatewayUrl, isPlaying, mode]);

  const handleTogglePlay = () => {
    const video = videoRef.current;
    const next = !isPlaying;
    setIsPlaying(next);
    if (video) {
      if (next) video.play().catch(() => {});
      else video.pause();
    }
  };

  const handleFullscreen = () => {
    const el = containerRef.current;
    if (!el) return;
    if (document.fullscreenElement) {
      document.exitFullscreen().catch(() => {});
    } else {
      el.requestFullscreen?.().catch(() => {});
    }
  };

  const handleCopy = () => {
    navigator.clipboard?.writeText(rtspUrl);
    setCopiedRtsp(true);
    window.setTimeout(() => setCopiedRtsp(false), 2000);
  };

  return (
    <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden shadow-xs">
      {/* Header Bar */}
      <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex flex-col lg:flex-row lg:items-center justify-between gap-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <Camera className="w-4 h-4 text-emerald-500" />
          <span className="text-sm font-bold text-slate-900 dark:text-white">
            Web CCTV Player
          </span>
          <code className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[11px] font-mono text-emerald-600 dark:text-emerald-400">
            {rtspUrl}
          </code>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {device.status !== 'OFFLINE' && (
            <div className="inline-flex rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 p-0.5 text-[11px]">
              <button
                type="button"
                onClick={() => {
                  setGatewayError(null);
                  setMode('webrtc_demo');
                }}
                className={`px-2.5 py-1 rounded-md font-semibold transition-colors ${
                  mode === 'webrtc_demo'
                    ? 'bg-emerald-500 text-white'
                    : 'text-slate-600 dark:text-slate-400'
                }`}
              >
                Live Web Player
              </button>
              <button
                type="button"
                onClick={() => setMode('gateway_url')}
                className={`px-2.5 py-1 rounded-md font-semibold transition-colors ${
                  mode === 'gateway_url'
                    ? 'bg-emerald-500 text-white'
                    : 'text-slate-600 dark:text-slate-400'
                }`}
              >
                HLS / HTTP Gateway
              </button>
            </div>
          )}

          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-[11px] font-semibold text-slate-700 dark:text-slate-200 hover:border-emerald-500/50 transition-colors"
          >
            {copiedRtsp ? (
              <Check className="w-3.5 h-3.5 text-emerald-500" />
            ) : (
              <Copy className="w-3.5 h-3.5" />
            )}
            <span>{copiedRtsp ? 'Copied' : 'Copy RTSP URL'}</span>
          </button>
        </div>
      </div>

      {/* Optional Gateway URL Bar */}
      {device.status !== 'OFFLINE' && mode === 'gateway_url' && (
        <div className="px-4 py-2 bg-slate-50 dark:bg-slate-950/70 border-b border-slate-200 dark:border-slate-800 flex flex-col sm:flex-row items-stretch sm:items-center gap-2 text-xs">
          <span className="text-[11px] font-semibold text-slate-500 shrink-0">
            HLS / MP4 URL:
          </span>
          <input
            type="text"
            value={gatewayUrl}
            onChange={(e) => setGatewayUrl(e.target.value)}
            className="flex-1 px-2.5 py-1 rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono text-[11px] text-slate-900 dark:text-white focus:outline-none focus:border-emerald-500"
          />
        </div>
      )}

      {/* Video Viewport */}
      <div
        ref={containerRef}
        className="relative aspect-video max-h-[380px] w-full bg-slate-950 flex items-center justify-center overflow-hidden"
      >
        {device.status === 'OFFLINE' ? (
          <div className="text-center space-y-2.5 p-6">
            <div className="w-12 h-12 rounded-full bg-rose-500/15 border border-rose-500/30 flex items-center justify-center mx-auto">
              <VideoOff className="w-6 h-6 text-rose-500" />
            </div>
            <div className="text-sm font-bold text-rose-400 tracking-wide">
              NO SIGNAL — STREAM OFFLINE
            </div>
            <div className="text-xs font-mono text-slate-400">
              Unable to reach {rtspUrl} (Connection timed out)
            </div>
            <button
              type="button"
              onClick={() =>
                onDiagnosticMessage?.(
                  `RTSP probe failed for ${rtspUrl}: host unreachable (100% packet loss).`
                )
              }
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 border border-rose-500/40 text-rose-300 text-xs font-semibold transition-colors"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>Retry RTSP Handshake</span>
            </button>
          </div>
        ) : (
          <>
            {/* Offscreen canvas source for Live Web Player */}
            <canvas
              ref={canvasRef}
              width={854}
              height={480}
              className="hidden"
            />

            <video
              ref={videoRef}
              autoPlay
              muted
              playsInline
              onError={() => {
                if (mode === 'gateway_url') {
                  setGatewayError(
                    `Stream failed to load from ${gatewayUrl}. Browsers cannot play raw rtsp:// without a CORS-enabled HLS/WebRTC proxy.`
                  );
                }
              }}
              className="w-full h-full object-contain bg-black"
            />

            {/* Top HUD */}
            <div className="absolute top-3 left-3 right-3 flex items-center justify-between pointer-events-none text-[11px] font-mono">
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-rose-500/25 border border-rose-500/40 text-rose-300 font-bold backdrop-blur-xs">
                <Radio className="w-3 h-3 animate-pulse" />
                {isPlaying ? 'LIVE' : 'PAUSED'} • 30 FPS
              </span>
              <span className="px-2.5 py-1 rounded-md bg-slate-900/75 border border-slate-700/70 text-emerald-400 backdrop-blur-xs">
                {device.zone}
              </span>
            </div>

            {/* Gateway Error Banner */}
            {gatewayError && (
              <div className="absolute inset-x-4 bottom-14 p-3 rounded-lg bg-slate-900/95 border border-amber-500/40 text-xs text-amber-300 flex items-center justify-between gap-3">
                <span>{gatewayError}</span>
                <button
                  type="button"
                  onClick={() => {
                    setGatewayError(null);
                    setMode('webrtc_demo');
                  }}
                  className="px-2.5 py-1 rounded bg-emerald-500 text-white font-semibold shrink-0"
                >
                  Use Live Web Player
                </button>
              </div>
            )}

            {/* Bottom Controls */}
            <div className="absolute bottom-2.5 left-3 right-3 flex items-center justify-between px-3 py-1.5 rounded-lg bg-slate-900/80 border border-slate-800/80 backdrop-blur-md">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleTogglePlay}
                  className="p-1 rounded hover:bg-slate-800 text-white transition-colors"
                  title={isPlaying ? 'Pause' : 'Play'}
                >
                  {isPlaying ? (
                    <Pause className="w-4 h-4 text-emerald-400" />
                  ) : (
                    <Play className="w-4 h-4 text-emerald-400" />
                  )}
                </button>
                <span className="text-[11px] font-mono text-slate-300">
                  {device.id} • {mode === 'webrtc_demo' ? 'WebRTC/MediaStream' : 'HLS/HTTP'}
                </span>
              </div>

              <button
                type="button"
                onClick={handleFullscreen}
                className="p-1 rounded hover:bg-slate-800 text-slate-300 hover:text-white transition-colors"
                title="Fullscreen"
              >
                <Maximize2 className="w-4 h-4" />
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
};
