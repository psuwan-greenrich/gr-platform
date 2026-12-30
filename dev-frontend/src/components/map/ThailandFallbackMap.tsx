import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Building2, KeyRound, MapPin, Settings, Zap } from 'lucide-react';
import { usePlatform } from '../../context/PlatformContext';
import {
  getClustersForLevel,
  getFilteredProjects,
} from '../../data/mockIIoTData';

// Project Thailand lat/lng onto a 1000x1200 SVG canvas
// Bounds: lat [5.5 .. 20.6], lng [97.2 .. 105.8]
function projectLatLng(lat: number, lng: number): { x: number; y: number } {
  const minLng = 97.2;
  const maxLng = 105.8;
  const minLat = 5.5;
  const maxLat = 20.6;
  const x = ((lng - minLng) / (maxLng - minLng)) * 680 + 160;
  const y = ((maxLat - lat) / (maxLat - minLat)) * 1020 + 90;
  return { x, y };
}

export const ThailandFallbackMap: React.FC = () => {
  const {
    projects,
    selection,
    setSelection,
    drillLevel,
    mapViewMode,
    setMapViewMode,
    theme,
    t,
  } = usePlatform();
  const navigate = useNavigate();

  const clusters = getClustersForLevel(projects, selection);
  const filtered = getFilteredProjects(projects, selection);
  const selectedProject =
    selection.projectId && projects.find((p) => p.id === selection.projectId);

  const isDark = theme === 'dark';

  // Smooth zoom transform centered on current filtered projects
  let scale = 1;
  if (drillLevel === 'REGION') scale = 1.45;
  else if (drillLevel === 'PROVINCE') scale = 1.9;
  else if (drillLevel === 'DISTRICT') scale = 2.4;
  else if (drillLevel === 'SUBDISTRICT' || drillLevel === 'PROJECT_SITE') scale = 2.8;

  let focusX = 500;
  let focusY = 600;
  if (drillLevel !== 'COUNTRY' && filtered.length > 0) {
    const avgLat = filtered.reduce((s, p) => s + p.lat, 0) / filtered.length;
    const avgLng = filtered.reduce((s, p) => s + p.lng, 0) / filtered.length;
    const pt = projectLatLng(avgLat, avgLng);
    focusX = pt.x;
    focusY = pt.y;
  }

  const translateX = 500 - focusX * scale;
  const translateY = 600 - focusY * scale;

  const bgGradient =
    mapViewMode === 'satellite'
      ? 'from-slate-950 via-emerald-950/30 to-slate-950'
      : mapViewMode === 'terrain'
      ? isDark
        ? 'from-slate-950 via-stone-900 to-slate-950'
        : 'from-stone-100 via-emerald-50 to-slate-100'
      : isDark
      ? 'from-slate-950 via-slate-900 to-slate-950'
      : 'from-slate-100 via-sky-50/40 to-slate-100';

  return (
    <div className={`relative w-full h-full overflow-hidden bg-gradient-to-br ${bgGradient}`}>
      {/* API Key Notice Banner */}
      <div className="absolute bottom-4 left-4 right-4 sm:right-auto sm:max-w-lg z-20 flex items-center justify-between gap-3 px-3.5 py-2.5 rounded-xl border border-amber-500/30 bg-white/95 dark:bg-slate-900/95 backdrop-blur-md shadow-xl">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-8 h-8 rounded-lg bg-amber-500/15 border border-amber-500/30 flex items-center justify-center shrink-0">
            <KeyRound className="w-4 h-4 text-amber-500" />
          </div>
          <div className="min-w-0">
            <div className="text-xs font-bold text-slate-900 dark:text-white truncate">
              {t.map.fallbackTitle}
            </div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
              {t.map.fallbackDescPrefix} <code className="font-mono text-emerald-500">VITE_GOOGLE_MAPS_API_KEY</code> {t.map.fallbackDescSuffix}
            </div>
          </div>
        </div>
        <button
          onClick={() => navigate('/settings')}
          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-amber-500 hover:bg-amber-600 text-white text-[11px] font-semibold shrink-0 transition-colors"
        >
          <Settings className="w-3.5 h-3.5" />
          <span>{t.map.addKey}</span>
        </button>
      </div>

      {selectedProject && (
        <div className="absolute bottom-4 right-4 z-20">
          <button
            onClick={() => setMapViewMode('floorplan')}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-600 text-white text-xs font-bold shadow-xl transition-all"
          >
            <Building2 className="w-4 h-4" />
            <span>{t.map.enterFloorplan}</span>
          </button>
        </div>
      )}

      {/* Interactive SVG Map Canvas */}
      <svg
        viewBox="0 0 1000 1200"
        preserveAspectRatio="xMidYMid meet"
        className="w-full h-full select-none"
      >
        <defs>
          <pattern id="geo-grid" width="50" height="50" patternUnits="userSpaceOnUse">
            <path
              d="M 50 0 L 0 0 0 50"
              fill="none"
              stroke={isDark ? 'rgba(148,163,184,0.07)' : 'rgba(15,23,42,0.06)'}
              strokeWidth="1"
            />
          </pattern>
        </defs>

        <rect width="1000" height="1200" fill="url(#geo-grid)" />

        <g
          style={{
            transform: `translate(${translateX}px, ${translateY}px) scale(${scale})`,
            transformOrigin: '0 0',
            transition: 'transform 550ms cubic-bezier(0.22, 1, 0.36, 1)',
          }}
        >
          {/* Stylized Thailand Silhouette */}
          <path
            d="M 325 130 L 385 105 L 445 145 L 485 185 L 555 215 L 660 220 L 745 270 L 795 340 L 780 420 L 725 465 L 645 480 L 580 515 L 555 585 L 520 625 L 480 615 L 455 570 L 420 585 L 380 650 L 350 740 L 335 840 L 370 910 L 430 965 L 485 1020 L 515 1065 L 460 1090 L 410 1045 L 355 980 L 305 900 L 290 800 L 305 700 L 330 610 L 315 530 L 275 450 L 250 360 L 265 260 L 290 185 Z"
            fill={
              mapViewMode === 'satellite'
                ? 'rgba(16, 185, 129, 0.14)'
                : isDark
                ? '#111c33'
                : '#e2e8f0'
            }
            stroke="#10B981"
            strokeOpacity={isDark ? 0.45 : 0.6}
            strokeWidth={2 / scale}
            strokeLinejoin="round"
          />

          {/* Region Reference Labels */}
          <text
            x="335"
            y="245"
            fontSize={14 / scale}
            fill={isDark ? 'rgba(148,163,184,0.45)' : 'rgba(71,85,105,0.55)'}
            fontWeight="700"
            letterSpacing="2"
          >
            NORTHERN
          </text>
          <text
            x="575"
            y="340"
            fontSize={14 / scale}
            fill={isDark ? 'rgba(148,163,184,0.45)' : 'rgba(71,85,105,0.55)'}
            fontWeight="700"
            letterSpacing="2"
          >
            NORTHEASTERN
          </text>
          <text
            x="385"
            y="495"
            fontSize={14 / scale}
            fill={isDark ? 'rgba(148,163,184,0.45)' : 'rgba(71,85,105,0.55)'}
            fontWeight="700"
            letterSpacing="2"
          >
            CENTRAL
          </text>
          <text
            x="490"
            y="595"
            fontSize={13 / scale}
            fill={isDark ? 'rgba(148,163,184,0.45)' : 'rgba(71,85,105,0.55)'}
            fontWeight="700"
            letterSpacing="2"
          >
            EASTERN
          </text>

          {/* Cluster / Project Markers */}
          {clusters.map((cluster) => {
            const pt = projectLatLng(cluster.lat, cluster.lng);
            const invScale = 1 / scale;
            const ringColor =
              cluster.status === 'CRITICAL'
                ? '#EF4444'
                : cluster.status === 'WARNING'
                ? '#F59E0B'
                : '#10B981';

            return (
              <g
                key={cluster.id}
                transform={`translate(${pt.x}, ${pt.y}) scale(${invScale})`}
                onClick={() => setSelection(cluster.selection)}
                className="cursor-pointer group"
              >
                <circle r="24" fill={ringColor} fillOpacity="0.18" />
                <circle
                  r="14"
                  fill={isDark ? '#0f172a' : '#ffffff'}
                  stroke={ringColor}
                  strokeWidth="3"
                />
                <text
                  textAnchor="middle"
                  dy="4"
                  fontSize="11"
                  fontWeight="800"
                  fill={isDark ? '#ffffff' : '#0f172a'}
                >
                  {cluster.projectCount}
                </text>

                {/* Label Pill */}
                <g transform="translate(20, -14)">
                  <rect
                    width={Math.max(125, cluster.label.length * 7.2 + 28)}
                    height="32"
                    rx="8"
                    fill={isDark ? 'rgba(15,23,42,0.92)' : 'rgba(255,255,255,0.95)'}
                    stroke={ringColor}
                    strokeWidth="1.2"
                  />
                  <text
                    x="10"
                    y="14"
                    fontSize="11"
                    fontWeight="700"
                    fill={isDark ? '#f8fafc' : '#0f172a'}
                  >
                    {cluster.label}
                  </text>
                  <text
                    x="10"
                    y="26"
                    fontSize="9.5"
                    fontFamily="monospace"
                    fill={isDark ? '#94a3b8' : '#475569'}
                  >
                    {cluster.totalPowerKw.toLocaleString()} kW • {cluster.onlineDevices}/{cluster.totalDevices}
                  </text>
                </g>
              </g>
            );
          })}

          {/* Single Selected Project Marker when viewing Geo map at Level 6 */}
          {selectedProject && (() => {
            const pt = projectLatLng(selectedProject.lat, selectedProject.lng);
            const invScale = 1 / scale;
            return (
              <g
                transform={`translate(${pt.x}, ${pt.y}) scale(${invScale})`}
                onClick={() => setMapViewMode('floorplan')}
                className="cursor-pointer"
              >
                <circle r="22" fill="#10B981" fillOpacity="0.25" />
                <circle r="12" fill="#10B981" stroke="#ffffff" strokeWidth="2.5" />
                <g transform="translate(18, -14)">
                  <rect
                    width="185"
                    height="34"
                    rx="8"
                    fill="#059669"
                    stroke="#6ee7b7"
                    strokeWidth="1.5"
                  />
                  <text x="10" y="14" fontSize="11" fontWeight="700" fill="#ffffff">
                    {selectedProject.name}
                  </text>
                  <text x="10" y="26" fontSize="9.5" fill="#d1fae5">
                    {t.map.openFloorplanHint}
                  </text>
                </g>
              </g>
            );
          })()}
        </g>
      </svg>

      {/* Top-right Map Mode Pill */}
      <div className="hidden md:flex items-center gap-1.5 absolute bottom-4 right-4 sm:right-auto sm:left-1/2 sm:-translate-x-1/2 pointer-events-none opacity-0" />
      <div className="hidden lg:flex items-center gap-2 absolute top-28 right-4 z-10 px-3 py-1.5 rounded-lg bg-white/85 dark:bg-slate-900/85 border border-slate-200 dark:border-slate-800 text-[11px] text-slate-600 dark:text-slate-300 backdrop-blur-md">
        <MapPin className="w-3.5 h-3.5 text-emerald-500" />
        <span>{t.map.clickClusterHint}</span>
        <Zap className="w-3.5 h-3.5 text-amber-500 ml-1" />
        <span>{t.map.levelLabel} <strong>{drillLevel}</strong></span>
      </div>
    </div>
  );
};
