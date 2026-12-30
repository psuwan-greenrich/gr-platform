import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  Check,
  CheckCheck,
  ExternalLink,
} from 'lucide-react';
import { usePlatform } from '../context/PlatformContext';

export const AlertsLogsPage: React.FC = () => {
  const { alerts, acknowledgeAlert, acknowledgeAllAlerts, t } = usePlatform();
  const navigate = useNavigate();
  const [severityFilter, setSeverityFilter] = useState<'ALL' | 'CRITICAL' | 'WARNING' | 'INFO'>('ALL');

  const filtered = useMemo(
    () =>
      alerts.filter(
        (a) => severityFilter === 'ALL' || a.severity === severityFilter
      ),
    [alerts, severityFilter]
  );

  const unackCount = alerts.filter((a) => !a.acknowledged).length;

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <AlertTriangle className="w-5 h-5 text-amber-500" />
            {t.alerts.title}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            {t.alerts.unackPrefix ? `${t.alerts.unackPrefix} ` : ''}{unackCount} {t.alerts.unackSuffix}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-1">
            {(['ALL', 'CRITICAL', 'WARNING', 'INFO'] as const).map((sev) => (
              <button
                key={sev}
                onClick={() => setSeverityFilter(sev)}
                className={`px-2.5 py-1 rounded text-[11px] font-semibold transition-colors ${
                  severityFilter === sev
                    ? 'bg-emerald-500 text-white'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                {sev}
              </button>
            ))}
          </div>

          <button
            onClick={acknowledgeAllAlerts}
            disabled={unackCount === 0}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-slate-900 dark:bg-slate-800 text-white text-xs font-semibold hover:bg-emerald-600 disabled:opacity-40 transition-colors"
          >
            <CheckCheck className="w-3.5 h-3.5" />
            <span>{t.alerts.acknowledgeAll}</span>
          </button>
        </div>
      </div>

      <div className="space-y-2.5">
        {filtered.map((alert) => {
          const sevBadge =
            alert.severity === 'CRITICAL'
              ? 'bg-rose-500/15 text-rose-500 border-rose-500/30'
              : alert.severity === 'WARNING'
              ? 'bg-amber-500/15 text-amber-500 border-amber-500/30'
              : 'bg-sky-500/15 text-sky-500 border-sky-500/30';

          return (
            <div
              key={alert.id}
              className={`p-4 rounded-xl border transition-all flex flex-col md:flex-row md:items-center justify-between gap-4 ${
                alert.acknowledged
                  ? 'border-slate-200 dark:border-slate-800 bg-white/60 dark:bg-slate-900/50 opacity-75'
                  : 'border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-sm'
              }`}
            >
              <div className="space-y-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${sevBadge}`}
                  >
                    {alert.severity}
                  </span>
                  <span className="font-mono text-[11px] text-slate-400">
                    {alert.id} • {alert.timestamp}
                  </span>
                  <span className="text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                    {alert.projectName}
                  </span>
                </div>
                <div className="text-sm font-bold text-slate-900 dark:text-white">
                  {alert.message}
                </div>
                <div className="text-xs text-slate-500 dark:text-slate-400 font-mono">
                  {t.alerts.deviceLabel} {alert.deviceName} | {t.alerts.metricLabel} {alert.metric} ={' '}
                  <span className="text-rose-500 font-bold">{alert.value}</span> ({t.alerts.limitLabel}{' '}
                  {alert.threshold})
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <button
                  onClick={() => navigate(`/devices/${alert.deviceId}`)}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium text-slate-700 dark:text-slate-300 hover:border-emerald-500/50 transition-colors"
                >
                  <span>{t.alerts.inspect}</span>
                  <ExternalLink className="w-3.5 h-3.5" />
                </button>

                {!alert.acknowledged ? (
                  <button
                    onClick={() => acknowledgeAlert(alert.id)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-white text-xs font-semibold transition-colors"
                  >
                    <Check className="w-3.5 h-3.5" />
                    <span>{t.alerts.acknowledge}</span>
                  </button>
                ) : (
                  <span className="text-[11px] font-medium text-slate-400 px-2">
                    {t.alerts.acknowledged}
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
