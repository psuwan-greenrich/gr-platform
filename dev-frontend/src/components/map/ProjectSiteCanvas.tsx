import React, { useRef, useState } from 'react';
import { TransformComponent, TransformWrapper } from 'react-zoom-pan-pinch';
import {
  BatteryCharging,
  Camera,
  CloudSun,
  Cpu,
  Droplets,
  Gauge,
  Maximize2,
  Router,
  Satellite,
  Zap,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { usePlatform } from '../../context/PlatformContext';
import type { DeviceCategory, IIoTDevice, ProjectSite } from '../../types/iiot';
import { DeviceHoverPopup } from './DeviceHoverPopup';

interface ProjectSiteCanvasProps {
  project: ProjectSite;
}

const CategoryIcon: React.FC<{ category: DeviceCategory; className?: string }> = ({
  category,
  className = 'w-3.5 h-3.5',
}) => {
  switch (category) {
    case 'INVERTER':
      return <Zap className={className} />;
    case 'WEATHER_STATION':
      return <CloudSun className={className} />;
    case 'ENERGY_METER':
      return <Gauge className={className} />;
    case 'WATER_METER':
      return <Droplets className={className} />;
    case 'BATTERY_ESS':
      return <BatteryCharging className={className} />;
    case 'CAMERA':
      return <Camera className={className} />;
    case 'IOT_GATEWAY':
    default:
      return <Router className={className} />;
  }
};

const SiteBlueprintSvg: React.FC<{ project: ProjectSite; isDark: boolean }> = ({
  project,
  isDark,
}) => {
  const bg = isDark ? '#0b1220' : '#f1f5f9';
  const grid = isDark ? 'rgba(148,163,184,0.08)' : 'rgba(15,23,42,0.07)';
  const padFill = isDark ? '#141e33' : '#e2e8f0';
  const padStroke = isDark ? '#334155' : '#94a3b8';
  const panelFill = isDark ? '#0f2942' : '#1e3a5f';
  const panelStroke = isDark ? '#38bdf8' : '#0284c7';
  const labelColor = isDark ? '#94a3b8' : '#475569';

  return (
    <svg
      viewBox="0 0 1200 720"
      className="w-full h-full select-none"
      xmlns="http://www.w3.org/2000/svg"
    >
      <defs>
        <pattern id="bp-grid" width="40" height="40" patternUnits="userSpaceOnUse">
          <path d="M 40 0 L 0 0 0 40" fill="none" stroke={grid} strokeWidth="1" />
        </pattern>
        <linearGradient id="solar-grad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor={panelFill} />
          <stop offset="100%" stopColor={isDark ? '#082f49' : '#0369a1'} />
        </linearGradient>
      </defs>

      {/* Base Blueprint Canvas */}
      <rect width="1200" height="720" fill={bg} />
      <rect width="1200" height="720" fill="url(#bp-grid)" />

      {/* Site Perimeter Fence */}
      <rect
        x="48"
        y="48"
        width="1104"
        height="624"
        rx="18"
        fill="none"
        stroke="#10B981"
        strokeOpacity="0.35"
        strokeWidth="2"
        strokeDasharray="10 6"
      />

      {/* Title Block Watermark */}
      <text
        x="74"
        y="86"
        fill={labelColor}
        fontSize="13"
        fontFamily="monospace"
        fontWeight="700"
        letterSpacing="1.5"
      >
        {project.code} // {project.name.toUpperCase()} — ARCHITECTURAL IIOT SITE PLAN ({project.capacityKw} kW)
      </text>

      {/* Main Underground DC/AC Bus Conduit */}
      <path
        d="M 280 280 L 620 280 L 620 480 L 760 480"
        fill="none"
        stroke="#10B981"
        strokeOpacity="0.45"
        strokeWidth="4"
        strokeDasharray="8 4"
      />
      <path
        d="M 260 500 L 620 500"
        fill="none"
        stroke="#38bdf8"
        strokeOpacity="0.45"
        strokeWidth="3"
        strokeDasharray="6 4"
      />

      {/* Zone A: Solar / Canopy / Rooftop Arrays (Isometric SketchUp style) */}
      <g>
        <rect
          x="90"
          y="120"
          width="560"
          height="260"
          rx="12"
          fill={padFill}
          stroke={padStroke}
          strokeWidth="1.5"
        />
        <text x="110" y="146" fill={labelColor} fontSize="11" fontFamily="monospace" fontWeight="600">
          {project.blueprintTheme === 'factory'
            ? 'ZONE A: ASSEMBLY HALL PV ROOFTOP ARRAY'
            : project.blueprintTheme === 'agro'
            ? 'ZONE A: AGRO-PV CANOPY & CROP ROWS'
            : 'ZONE A: PHOTOVOLTAIC ARRAY BLOCKS A & B'}
        </text>
        {/* 3x4 Solar Panel Rows */}
        {[0, 1, 2].map((row) =>
          [0, 1, 2, 3].map((col) => {
            const x = 115 + col * 130;
            const y = 165 + row * 66;
            return (
              <g key={`${row}-${col}`} transform={`translate(${x}, ${y}) skewX(-10)`}>
                <rect
                  width="112"
                  height="48"
                  rx="4"
                  fill="url(#solar-grad)"
                  stroke={panelStroke}
                  strokeOpacity="0.65"
                  strokeWidth="1.2"
                />
                <line x1="37" y1="0" x2="37" y2="48" stroke={panelStroke} strokeOpacity="0.3" />
                <line x1="74" y1="0" x2="74" y2="48" stroke={panelStroke} strokeOpacity="0.3" />
                <line x1="0" y1="24" x2="112" y2="24" stroke={panelStroke} strokeOpacity="0.3" />
              </g>
            );
          })
        )}
      </g>

      {/* Zone B: Weather / Environmental Station Pad */}
      <g>
        <rect
          x="720"
          y="120"
          width="380"
          height="170"
          rx="12"
          fill={padFill}
          stroke={padStroke}
          strokeWidth="1.5"
        />
        <text x="740" y="146" fill={labelColor} fontSize="11" fontFamily="monospace" fontWeight="600">
          ZONE B: METEOROLOGICAL &amp; FIELD SENSORS
        </text>
        <circle
          cx="864"
          cy="208"
          r="46"
          fill="none"
          stroke="#10B981"
          strokeOpacity="0.3"
          strokeWidth="1.5"
          strokeDasharray="4 4"
        />
        <circle cx="864" cy="208" r="24" fill="#10B981" fillOpacity="0.12" />
      </g>

      {/* Zone C: Battery Energy Storage System (BESS) */}
      <g>
        <rect
          x="90"
          y="420"
          width="360"
          height="210"
          rx="12"
          fill={padFill}
          stroke={padStroke}
          strokeWidth="1.5"
        />
        <text x="110" y="446" fill={labelColor} fontSize="11" fontFamily="monospace" fontWeight="600">
          ZONE C: BESS STORAGE &amp; COOLING PAD
        </text>
        {/* 2 Isometric Battery Containers */}
        <rect
          x="130"
          y="475"
          width="240"
          height="62"
          rx="6"
          fill={isDark ? '#1e293b' : '#cbd5e1'}
          stroke="#10B981"
          strokeOpacity="0.5"
          strokeWidth="1.5"
        />
        <rect
          x="130"
          y="550"
          width="240"
          height="52"
          rx="6"
          fill={isDark ? '#1e293b' : '#cbd5e1'}
          stroke={padStroke}
          strokeWidth="1.5"
        />
      </g>

      {/* Zone D: Main Substation, MDB & Edge Control Room */}
      <g>
        <rect
          x="490"
          y="420"
          width="610"
          height="210"
          rx="12"
          fill={padFill}
          stroke={padStroke}
          strokeWidth="1.5"
        />
        <text x="512" y="446" fill={labelColor} fontSize="11" fontFamily="monospace" fontWeight="600">
          ZONE D: SUBSTATION, MDB SWITCHGEAR &amp; EDGE IIOT RACK
        </text>
        {/* Switchgear Cabinets */}
        {[0, 1, 2, 3].map((idx) => (
          <rect
            key={idx}
            x={530 + idx * 115}
            y={480}
            width="92"
            height="110"
            rx="6"
            fill={isDark ? '#0f172a' : '#f8fafc'}
            stroke={padStroke}
            strokeWidth="1.5"
          />
        ))}
      </g>
    </svg>
  );
};

export const ProjectSiteCanvas: React.FC<ProjectSiteCanvasProps> = ({ project }) => {
  const { theme, setMapViewMode, t } = usePlatform();
  const [hoveredDevice, setHoveredDevice] = useState<IIoTDevice | null>(null);
  const closeTimeoutRef = useRef<number | null>(null);

  const handlePinEnter = (device: IIoTDevice) => {
    if (closeTimeoutRef.current) {
      window.clearTimeout(closeTimeoutRef.current);
      closeTimeoutRef.current = null;
    }
    setHoveredDevice(device);
  };

  const handlePinLeave = () => {
    closeTimeoutRef.current = window.setTimeout(() => {
      setHoveredDevice(null);
    }, 180);
  };

  const handlePopupEnter = () => {
    if (closeTimeoutRef.current) {
      window.clearTimeout(closeTimeoutRef.current);
      closeTimeoutRef.current = null;
    }
  };

  const handlePopupLeave = () => {
    closeTimeoutRef.current = window.setTimeout(() => {
      setHoveredDevice(null);
    }, 150);
  };

  return (
    <div className="relative w-full h-full overflow-hidden bg-slate-100 dark:bg-slate-950">
      <TransformWrapper
        initialScale={1}
        minScale={0.75}
        maxScale={3}
        centerOnInit
        wheel={{ step: 0.12 }}
      >
        {({ zoomIn, zoomOut, resetTransform }) => (
          <>
            {/* Top-Right Site Controls */}
            <div className="absolute bottom-5 right-5 z-20 flex items-center gap-2">
              <button
                onClick={() => setMapViewMode('satellite')}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white/90 dark:bg-slate-900/90 backdrop-blur-md text-xs font-semibold text-slate-700 dark:text-slate-200 hover:border-emerald-500/50 hover:text-emerald-500 shadow-lg transition-all"
              >
                <Satellite className="w-3.5 h-3.5" />
                <span>{t.map.switchToSatellite}</span>
              </button>

              <div className="flex items-center rounded-xl border border-slate-200 dark:border-slate-700 bg-white/90 dark:bg-slate-900/90 backdrop-blur-md shadow-lg overflow-hidden">
                <button
                  onClick={() => zoomIn()}
                  title="Zoom In"
                  className="p-2 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
                >
                  <ZoomIn className="w-4 h-4" />
                </button>
                <button
                  onClick={() => zoomOut()}
                  title="Zoom Out"
                  className="p-2 border-x border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
                >
                  <ZoomOut className="w-4 h-4" />
                </button>
                <button
                  onClick={() => resetTransform()}
                  title="Reset View"
                  className="p-2 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
                >
                  <Maximize2 className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Legend Pill */}
            <div className="absolute bottom-5 left-5 z-20 hidden sm:flex items-center gap-3 px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white/90 dark:bg-slate-900/90 backdrop-blur-md text-[11px] shadow-lg">
              <span className="font-semibold text-slate-700 dark:text-slate-200 flex items-center gap-1.5">
                <Cpu className="w-3.5 h-3.5 text-emerald-500" />
                {project.devices.length} {t.map.iiotNodes}
              </span>
              <span className="text-slate-300 dark:text-slate-700">|</span>
              <span className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
                <span className="w-2 h-2 rounded-full bg-emerald-500" /> {t.map.online}
              </span>
              <span className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
                <span className="w-2 h-2 rounded-full bg-amber-500" /> {t.map.warning}
              </span>
              <span className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
                <span className="w-2 h-2 rounded-full bg-rose-500" /> {t.map.critical}
              </span>
            </div>

            <TransformComponent
              wrapperStyle={{ width: '100%', height: '100%' }}
              contentStyle={{
                width: '100%',
                height: '100%',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <div className="relative w-full max-w-[1180px] aspect-[1200/720] m-auto shadow-2xl rounded-2xl overflow-visible">
                <div className="w-full h-full rounded-2xl overflow-hidden border border-slate-200 dark:border-slate-800">
                  <SiteBlueprintSvg project={project} isDark={theme === 'dark'} />
                </div>

                {/* Interactive IIoT Device Pins */}
                {project.devices.map((device) => {
                  const isHovered = hoveredDevice?.id === device.id;
                  const pinColors =
                    device.status === 'CRITICAL' || device.status === 'OFFLINE'
                      ? {
                          ring: 'bg-rose-500',
                          border: 'border-rose-400',
                          bg: 'bg-rose-600',
                        }
                      : device.status === 'WARNING'
                      ? {
                          ring: 'bg-amber-500',
                          border: 'border-amber-400',
                          bg: 'bg-amber-500',
                        }
                      : {
                          ring: 'bg-emerald-500',
                          border: 'border-emerald-400',
                          bg: 'bg-emerald-600',
                        };

                  return (
                    <div
                      key={device.id}
                      style={{
                        left: `${device.xPercent}%`,
                        top: `${device.yPercent}%`,
                      }}
                      className="absolute -translate-x-1/2 -translate-y-1/2 z-30"
                      onMouseEnter={() => handlePinEnter(device)}
                      onMouseLeave={handlePinLeave}
                    >
                      {/* Pulsing Status Halo */}
                      <span
                        className={`absolute inset-0 -m-1.5 rounded-full opacity-50 animate-pulse-ring ${pinColors.ring}`}
                      />

                      {/* Pin Button */}
                      <button
                        type="button"
                        className={`relative flex items-center gap-1.5 px-2.5 py-1.5 rounded-full border-2 ${pinColors.border} ${pinColors.bg} text-white shadow-lg transition-transform duration-150 hover:scale-110`}
                      >
                        <CategoryIcon category={device.category} className="w-3.5 h-3.5" />
                        <span className="text-[11px] font-bold font-mono tracking-tight">
                          {device.id}
                        </span>
                      </button>

                      {/* Hover Telemetry Popover */}
                      {isHovered && (
                        <DeviceHoverPopup
                          device={device}
                          onMouseEnter={handlePopupEnter}
                          onMouseLeave={handlePopupLeave}
                        />
                      )}
                    </div>
                  );
                })}
              </div>
            </TransformComponent>
          </>
        )}
      </TransformWrapper>
    </div>
  );
};
