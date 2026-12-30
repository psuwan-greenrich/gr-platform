import React, { useState } from 'react';
import {
  CheckCircle2,
  Database,
  FlaskConical,
  KeyRound,
  Languages,
  RefreshCw,
  Settings,
  ShieldAlert,
  Sliders,
} from 'lucide-react';
import { usePlatform } from '../context/PlatformContext';

export const SettingsPage: React.FC = () => {
  const {
    googleMapsApiKey,
    setGoogleMapsApiKey,
    thresholdRules,
    updateThresholdRule,
    language,
    setLanguage,
    dataSource,
    setDataSource,
    pgError,
    pgRowCount,
    refreshTelemetry,
    t,
  } = usePlatform();

  const [apiKeyInput, setApiKeyInput] = useState(googleMapsApiKey);
  const [savedNotice, setSavedNotice] = useState(false);
  const [pgHealth, setPgHealth] = useState<{
    checking: boolean;
    ok?: boolean;
    host?: string;
    port?: number;
    database?: string;
    table?: string;
    rowCount?: number;
    latestTime?: string | null;
    error?: string;
  }>({ checking: false });

  const testPgConnection = async () => {
    setPgHealth({ checking: true });
    try {
      const res = await fetch('/api/pg/health');
      const data = await res.json();
      setPgHealth({ checking: false, ...data });
      if (data.ok && dataSource === 'postgresql') {
        await refreshTelemetry();
      }
    } catch (err) {
      setPgHealth({
        checking: false,
        ok: false,
        error: err instanceof Error ? err.message : 'Request failed',
      });
    }
  };

  const handleSaveApiKey = (e: React.FormEvent) => {
    e.preventDefault();
    setGoogleMapsApiKey(apiKeyInput);
    setSavedNotice(true);
    window.setTimeout(() => setSavedNotice(false), 3000);
  };

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <Settings className="w-5 h-5 text-emerald-500" />
          {t.settings.title}
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
          {t.settings.subtitle}
        </p>
      </div>

      {/* Data Source & PostgreSQL Connection */}
      <div className="p-5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
              <Database className="w-4 h-4 text-emerald-500" />
              <span>Telemetry Data Source</span>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Switch between live PostgreSQL (<code className="font-mono">mqtt_consumer</code>) and simulated Demo data for testing.
            </p>
          </div>

          <div className="inline-flex items-center rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 p-1 shrink-0">
            <button
              type="button"
              onClick={() => setDataSource('postgresql')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-bold transition-colors ${
                dataSource === 'postgresql'
                  ? 'bg-emerald-500 text-white'
                  : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
              }`}
            >
              <Database className="w-3.5 h-3.5" />
              PostgreSQL Live
            </button>
            <button
              type="button"
              onClick={() => setDataSource('demo')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-bold transition-colors ${
                dataSource === 'demo'
                  ? 'bg-amber-500 text-white'
                  : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
              }`}
            >
              <FlaskConical className="w-3.5 h-3.5" />
              Demo Mode
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-200 dark:border-slate-800 text-xs">
          <div className="text-slate-600 dark:text-slate-300 space-y-0.5">
            {dataSource === 'postgresql' ? (
              pgError ? (
                <span className="text-rose-500 font-medium">Error: {pgError}</span>
              ) : (
                <span>
                  Streaming from PostgreSQL · <span className="font-mono font-semibold">{pgRowCount}</span> recent samples loaded
                </span>
              )
            ) : (
              <span className="text-amber-500 font-medium">
                Running local 2-second simulated Demo telemetry
              </span>
            )}
            {pgHealth.ok !== undefined && (
              <div className="text-[11px] text-slate-500 dark:text-slate-400 font-mono">
                {pgHealth.ok
                  ? `Connected: ${pgHealth.host}:${pgHealth.port}/${pgHealth.database} (${pgHealth.table}, ${pgHealth.rowCount} rows)`
                  : `Health check failed: ${pgHealth.error}`}
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={testPgConnection}
            disabled={pgHealth.checking}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:border-emerald-500/50 hover:text-emerald-500 transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${pgHealth.checking ? 'animate-spin' : ''}`} />
            <span>{pgHealth.checking ? 'Testing...' : 'Test PG Connection'}</span>
          </button>
        </div>
      </div>

      {/* Language Configuration */}
      <div className="p-5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
            <Languages className="w-4 h-4 text-emerald-500" />
            <span>{t.settings.languageTitle}</span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {t.settings.languageDesc}
          </p>
        </div>

        <div className="inline-flex items-center rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 p-1 shrink-0">
          <button
            type="button"
            onClick={() => setLanguage('en')}
            className={`px-3 py-1.5 rounded-md text-xs font-bold transition-colors ${
              language === 'en'
                ? 'bg-emerald-500 text-white'
                : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
            }`}
          >
            English (EN)
          </button>
          <button
            type="button"
            onClick={() => setLanguage('th')}
            className={`px-3 py-1.5 rounded-md text-xs font-bold transition-colors ${
              language === 'th'
                ? 'bg-emerald-500 text-white'
                : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
            }`}
          >
            ภาษาไทย (TH)
          </button>
        </div>
      </div>

      {/* Google Maps API Key Configuration */}
      <form
        onSubmit={handleSaveApiKey}
        className="p-5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-4"
      >
        <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
          <KeyRound className="w-4 h-4 text-emerald-500" />
          <span>{t.settings.apiKeyTitle}</span>
        </div>
        <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed">
          {t.settings.apiKeyDesc}
        </p>

        <div className="flex flex-col sm:flex-row gap-2.5">
          <input
            type="password"
            value={apiKeyInput}
            onChange={(e) => setApiKeyInput(e.target.value)}
            placeholder="AIzaSy..."
            className="flex-1 px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-xs font-mono text-slate-900 dark:text-white focus:outline-none focus:border-emerald-500"
          />
          <button
            type="submit"
            className="px-4 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-white text-xs font-semibold transition-colors"
          >
            {t.settings.saveApiKey}
          </button>
          {googleMapsApiKey && (
            <button
              type="button"
              onClick={() => {
                setApiKeyInput('');
                setGoogleMapsApiKey('');
              }}
              className="px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-600 dark:text-slate-300 hover:border-rose-500/50 hover:text-rose-500 transition-colors"
            >
              {t.settings.clear}
            </button>
          )}
        </div>

        {savedNotice && (
          <div className="flex items-center gap-1.5 text-xs text-emerald-500 font-medium">
            <CheckCircle2 className="w-4 h-4" />
            <span>{t.settings.savedNotice}</span>
          </div>
        )}
      </form>

      {/* Threshold Rules */}
      <div className="p-5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-4">
        <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
          <Sliders className="w-4 h-4 text-emerald-500" />
          <span>{t.settings.thresholdTitle}</span>
        </div>

        <div className="divide-y divide-slate-200 dark:divide-slate-800">
          {thresholdRules.map((rule) => (
            <div
              key={rule.id}
              className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
            >
              <div>
                <div className="text-xs font-bold text-slate-900 dark:text-white flex items-center gap-2">
                  <ShieldAlert className="w-3.5 h-3.5 text-amber-500" />
                  <span>{rule.label}</span>
                </div>
                <div className="text-[11px] font-mono text-slate-500 mt-0.5">
                  Metric Key: {rule.metricKey} ({rule.unit})
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <label className="flex items-center gap-1.5 text-[11px] text-amber-500 font-semibold">
                  <span>{t.settings.warnLabel}</span>
                  <input
                    type="number"
                    value={rule.warnValue}
                    onChange={(e) =>
                      updateThresholdRule({
                        ...rule,
                        warnValue: Number(e.target.value),
                      })
                    }
                    className="w-16 px-2 py-1 rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-xs font-mono text-slate-900 dark:text-white"
                  />
                </label>

                <label className="flex items-center gap-1.5 text-[11px] text-rose-500 font-semibold">
                  <span>{t.settings.critLabel}</span>
                  <input
                    type="number"
                    value={rule.critValue}
                    onChange={(e) =>
                      updateThresholdRule({
                        ...rule,
                        critValue: Number(e.target.value),
                      })
                    }
                    className="w-16 px-2 py-1 rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-xs font-mono text-slate-900 dark:text-white"
                  />
                </label>

                <button
                  type="button"
                  onClick={() =>
                    updateThresholdRule({ ...rule, enabled: !rule.enabled })
                  }
                  className={`px-2.5 py-1 rounded-full text-[10px] font-bold border transition-colors ${
                    rule.enabled
                      ? 'bg-emerald-500/15 text-emerald-500 border-emerald-500/30'
                      : 'bg-slate-500/15 text-slate-400 border-slate-500/30'
                  }`}
                >
                  {rule.enabled ? t.settings.enabled : t.settings.disabled}
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
