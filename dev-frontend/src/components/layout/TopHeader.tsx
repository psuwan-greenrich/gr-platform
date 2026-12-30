import React from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  ChevronRight,
  Database,
  FlaskConical,
  Languages,
  MapPin,
  Moon,
  Radio,
  Sun,
} from 'lucide-react';
import { usePlatform } from '../../context/PlatformContext';
import type { DrillSelection } from '../../types/iiot';

export const TopHeader: React.FC = () => {
  const {
    theme,
    toggleTheme,
    language,
    setLanguage,
    t,
    selection,
    setSelection,
    drillBack,
    drillLevel,
    projects,
    lastTick,
    wsConnected,
    dataSource,
    setDataSource,
    pgError,
  } = usePlatform();

  const location = useLocation();
  const navigate = useNavigate();

  const selectedProject = selection.projectId
    ? projects.find((p) => p.id === selection.projectId)
    : undefined;

  const breadcrumbs: { label: string; nextSelection: DrillSelection }[] = [
    { label: selection.country, nextSelection: { country: selection.country } },
  ];

  if (selection.region) {
    breadcrumbs.push({
      label: selection.region,
      nextSelection: { country: selection.country, region: selection.region },
    });
  }
  if (selection.province) {
    breadcrumbs.push({
      label: selection.province,
      nextSelection: {
        country: selection.country,
        region: selection.region,
        province: selection.province,
      },
    });
  }
  if (selection.district) {
    breadcrumbs.push({
      label: selection.district,
      nextSelection: {
        country: selection.country,
        region: selection.region,
        province: selection.province,
        district: selection.district,
      },
    });
  }
  if (selection.subdistrict) {
    breadcrumbs.push({
      label: selection.subdistrict,
      nextSelection: {
        country: selection.country,
        region: selection.region,
        province: selection.province,
        district: selection.district,
        subdistrict: selection.subdistrict,
      },
    });
  }
  if (selectedProject) {
    breadcrumbs.push({
      label: selectedProject.name,
      nextSelection: selection,
    });
  }

  const canZoomOut = drillLevel !== 'COUNTRY';

  return (
    <header className="h-14 shrink-0 px-4 flex items-center justify-between gap-3 border-b border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-slate-900/80 backdrop-blur-md z-20">
      {/* Left: Back / Zoom Out & Breadcrumbs */}
      <div className="flex items-center gap-2.5 min-w-0">
        {location.pathname === '/' ? (
          <button
            onClick={drillBack}
            disabled={!canZoomOut}
            className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium border transition-all shrink-0 ${
              canZoomOut
                ? 'border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-slate-200 hover:border-emerald-500/50 hover:text-emerald-600 dark:hover:text-emerald-400'
                : 'border-transparent bg-slate-100/60 dark:bg-slate-800/40 text-slate-400 dark:text-slate-600 cursor-not-allowed'
            }`}
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>{t.header.backZoomOut}</span>
          </button>
        ) : (
          <button
            onClick={() => navigate('/')}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-slate-200 hover:border-emerald-500/50 hover:text-emerald-600 dark:hover:text-emerald-400 transition-all shrink-0"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>{t.header.mapExplorer}</span>
          </button>
        )}

        <nav className="flex items-center gap-1 text-xs overflow-x-auto no-scrollbar">
          <MapPin className="w-3.5 h-3.5 text-emerald-500 shrink-0 mr-0.5" />
          {breadcrumbs.map((crumb, idx) => {
            const isLast = idx === breadcrumbs.length - 1;
            return (
              <React.Fragment key={`${crumb.label}-${idx}`}>
                {idx > 0 && (
                  <ChevronRight className="w-3.5 h-3.5 text-slate-400 dark:text-slate-600 shrink-0" />
                )}
                <button
                  onClick={() => {
                    setSelection(crumb.nextSelection);
                    if (location.pathname !== '/') navigate('/');
                  }}
                  className={`px-1.5 py-0.5 rounded whitespace-nowrap transition-colors ${
                    isLast
                      ? 'font-semibold text-emerald-600 dark:text-emerald-400 bg-emerald-500/10'
                      : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800'
                  }`}
                >
                  {crumb.label}
                </button>
              </React.Fragment>
            );
          })}
        </nav>
      </div>

      {/* Right: Data Source Toggle + Live Telemetry Indicator + Language Switcher + Theme Toggle */}
      <div className="flex items-center gap-2 shrink-0">
        {/* PostgreSQL / Demo Data Source Switcher */}
        <div
          title="Switch between live PostgreSQL data and Demo test data"
          className="inline-flex items-center rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 p-0.5"
        >
          <button
            type="button"
            onClick={() => setDataSource('postgresql')}
            className={`inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px] font-bold transition-colors ${
              dataSource === 'postgresql'
                ? 'bg-emerald-500 text-white shadow-xs'
                : 'text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
            }`}
          >
            <Database className="w-3 h-3" />
            <span>PG Live</span>
          </button>
          <button
            type="button"
            onClick={() => setDataSource('demo')}
            className={`inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px] font-bold transition-colors ${
              dataSource === 'demo'
                ? 'bg-amber-500 text-white shadow-xs'
                : 'text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
            }`}
          >
            <FlaskConical className="w-3 h-3" />
            <span>Demo</span>
          </button>
        </div>

        <div
          title={pgError || undefined}
          className={`hidden md:flex items-center gap-2 px-2.5 py-1 rounded-full border text-[11px] font-medium ${
            wsConnected
              ? 'bg-emerald-500/10 border-emerald-500/25 text-emerald-600 dark:text-emerald-400'
              : 'bg-rose-500/10 border-rose-500/25 text-rose-600 dark:text-rose-400'
          }`}
        >
          <Radio className={`w-3 h-3 ${wsConnected ? 'animate-pulse' : ''}`} />
          <span>
            {dataSource === 'demo'
              ? 'Demo Sim'
              : wsConnected
                ? t.header.liveStream
                : 'PG Offline'}
          </span>
          <span className="font-mono text-[10px] opacity-80">{lastTick}</span>
        </div>

        {/* TH / EN Language Switcher */}
        <div
          title={t.header.switchLanguage}
          className="inline-flex items-center rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 p-0.5"
        >
          <Languages className="w-3.5 h-3.5 text-slate-400 ml-1.5 mr-1 hidden sm:block" />
          <button
            type="button"
            onClick={() => setLanguage('en')}
            className={`px-2 py-1 rounded-md text-[11px] font-bold transition-colors ${
              language === 'en'
                ? 'bg-emerald-500 text-white shadow-xs'
                : 'text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
            }`}
          >
            EN
          </button>
          <button
            type="button"
            onClick={() => setLanguage('th')}
            className={`px-2 py-1 rounded-md text-[11px] font-bold transition-colors ${
              language === 'th'
                ? 'bg-emerald-500 text-white shadow-xs'
                : 'text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
            }`}
          >
            ไทย
          </button>
        </div>

        <button
          onClick={toggleTheme}
          title={theme === 'dark' ? t.header.switchToLight : t.header.switchToDark}
          className="w-8 h-8 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 flex items-center justify-center text-slate-600 dark:text-slate-300 hover:border-emerald-500/50 hover:text-emerald-500 transition-colors"
        >
          {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
        </button>
      </div>
    </header>
  );
};
