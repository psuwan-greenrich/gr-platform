import React from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Clock, Cpu, Video, VideoOff } from 'lucide-react';
import { usePlatform } from '../../context/PlatformContext';
import type { IIoTDevice } from '../../types/iiot';

interface DeviceHoverPopupProps {
  device: IIoTDevice;
  onMouseEnter: () => void;
  onMouseLeave: () => void;
}

const MiniSparkline: React.FC<{ values: number[]; color: string }> = ({
  values,
  color,
}) => {
  if (values.length < 2) return null;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const width = 56;
  const height = 18;

  const points = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * width;
      const y = height - ((v - min) / range) * (height - 4) - 2;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');

  return (
    <svg width={width} height={height} className="overflow-visible shrink-0">
      <polyline
        fill="none"
        stroke={color}
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
        points={points}
      />
    </svg>
  );
};

export const DeviceHoverPopup: React.FC<DeviceHoverPopupProps> = ({
  device,
  onMouseEnter,
  onMouseLeave,
}) => {
  const navigate = useNavigate();
  const { t } = usePlatform();

  const statusConfig = {
    ONLINE: {
      badge: 'bg-emerald-500/15 text-emerald-500 border-emerald-500/30',
      spark: '#10B981',
    },
    WARNING: {
      badge: 'bg-amber-500/15 text-amber-500 border-amber-500/30',
      spark: '#F59E0B',
    },
    CRITICAL: {
      badge: 'bg-rose-500/15 text-rose-500 border-rose-500/30',
      spark: '#EF4444',
    },
    OFFLINE: {
      badge: 'bg-rose-500/15 text-rose-500 border-rose-500/30',
      spark: '#EF4444',
    },
  }[device.status];

  // Position popup smartly so it doesn't clip near edges
  const openLeft = device.xPercent > 62;
  const openTop = device.yPercent > 60;

  return (
    <div
      onMouseEnter={onMouseEnter}
      onMouseLeave={onMouseLeave}
      onClick={(e) => e.stopPropagation()}
      style={{
        left: openLeft ? 'auto' : 'calc(100% + 12px)',
        right: openLeft ? 'calc(100% + 12px)' : 'auto',
        top: openTop ? 'auto' : '-16px',
        bottom: openTop ? '-16px' : 'auto',
      }}
      className="absolute z-40 w-80 rounded-xl border border-slate-200/90 dark:border-slate-700/80 bg-white/95 dark:bg-slate-900/95 backdrop-blur-xl shadow-2xl shadow-slate-950/30 p-3.5 text-left pointer-events-auto"
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-2 pb-2.5 border-b border-slate-200 dark:border-slate-800">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5 text-[10px] font-mono text-slate-400 dark:text-slate-500">
            <Cpu className="w-3 h-3 text-emerald-500 shrink-0" />
            <span>{device.zone}</span>
          </div>
          <div className="text-xs font-bold text-slate-900 dark:text-white truncate mt-0.5">
            {device.name}
          </div>
        </div>
        <span
          className={`px-2 py-0.5 rounded-full text-[10px] font-bold border shrink-0 ${statusConfig.badge}`}
        >
          {device.status}
        </span>
      </div>

      {/* RTSP Stream Banner if Camera */}
      {device.rtspUrl && (
        <div
          className={`mt-2 px-2.5 py-1.5 rounded-lg border text-[10px] font-mono flex items-center gap-1.5 truncate ${
            device.status === 'OFFLINE'
              ? 'bg-rose-500/10 border-rose-500/30 text-rose-500'
              : 'bg-emerald-500/10 border-emerald-500/25 text-emerald-500'
          }`}
        >
          {device.status === 'OFFLINE' ? (
            <VideoOff className="w-3.5 h-3.5 shrink-0" />
          ) : (
            <Video className="w-3.5 h-3.5 shrink-0" />
          )}
          <span className="truncate">{device.rtspUrl}</span>
        </div>
      )}

      {/* Live Metrics */}
      <div className="py-2.5 space-y-2">
        {device.metrics.slice(0, 4).map((metric) => (
          <div
            key={metric.key}
            className="flex items-center justify-between gap-2 px-2 py-1.5 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-100 dark:border-slate-800"
          >
            <div className="min-w-0">
              <div className="text-[10px] text-slate-500 dark:text-slate-400 truncate">
                {metric.label}
              </div>
              <div className="text-xs font-bold font-mono text-slate-900 dark:text-white">
                {metric.value}{' '}
                <span className="text-[10px] font-normal text-slate-400">
                  {metric.unit}
                </span>
              </div>
            </div>
            <MiniSparkline values={metric.history} color={statusConfig.spark} />
          </div>
        ))}
      </div>

      {/* Footer / Action */}
      <div className="pt-2 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1 text-[10px] text-slate-400 font-mono">
          <Clock className="w-3 h-3" />
          {device.lastUpdated}
        </span>
        <button
          onClick={() => navigate(`/devices/${device.id}`)}
          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-white text-[11px] font-semibold transition-colors shadow-xs"
        >
          <span>{t.map.viewFullTelemetry}</span>
          <ArrowRight className="w-3 h-3" />
        </button>
      </div>
    </div>
  );
};
