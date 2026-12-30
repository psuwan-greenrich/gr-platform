import React from 'react';
import { AlertTriangle, Building2, Cpu, Zap } from 'lucide-react';
import { usePlatform } from '../../context/PlatformContext';
import { computeProjectStats, getFilteredProjects } from '../../data/mockIIoTData';

export const FloatingKpiBar: React.FC = () => {
  const { projects, selection, drillLevel, t } = usePlatform();
  const filteredProjects = getFilteredProjects(projects, selection);
  const stats = computeProjectStats(filteredProjects);

  const cards = [
    {
      label: t.kpi.totalProjects,
      value: `${stats.totalProjects}`,
      sub: drillLevel === 'COUNTRY' ? t.kpi.nationwideFleet : `${t.kpi.scopePrefix} ${drillLevel}`,
      icon: Building2,
      accent: 'text-emerald-500',
      bg: 'bg-emerald-500/10 border-emerald-500/20',
    },
    {
      label: t.kpi.onlineDevices,
      value: `${stats.onlineDevices} / ${stats.totalDevices}`,
      sub: `${
        stats.totalDevices > 0
          ? Math.round((stats.onlineDevices / stats.totalDevices) * 100)
          : 0
      }${t.kpi.operationalSuffix}`,
      icon: Cpu,
      accent: 'text-sky-500',
      bg: 'bg-sky-500/10 border-sky-500/20',
    },
    {
      label: t.kpi.activeAlerts,
      value: `${stats.activeAlerts}`,
      sub: stats.activeAlerts > 0 ? t.kpi.requiresAttention : t.kpi.allNominal,
      icon: AlertTriangle,
      accent: stats.activeAlerts > 0 ? 'text-amber-500' : 'text-emerald-500',
      bg:
        stats.activeAlerts > 0
          ? 'bg-amber-500/10 border-amber-500/25'
          : 'bg-emerald-500/10 border-emerald-500/20',
    },
    {
      label: t.kpi.totalPowerYield,
      value: `${stats.totalPowerKw.toLocaleString()} kW`,
      sub: t.kpi.realtimeOutput,
      icon: Zap,
      accent: 'text-emerald-500',
      bg: 'bg-emerald-500/10 border-emerald-500/20',
    },
  ];

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-2.5 pointer-events-auto">
      {cards.map((card) => {
        const Icon = card.icon;
        return (
          <div
            key={card.label}
            className="flex items-center gap-3 px-3.5 py-2.5 rounded-xl border border-slate-200/80 dark:border-slate-700/70 bg-white/90 dark:bg-slate-900/85 backdrop-blur-md shadow-lg shadow-slate-950/5 dark:shadow-slate-950/30"
          >
            <div
              className={`w-9 h-9 rounded-lg border flex items-center justify-center shrink-0 ${card.bg}`}
            >
              <Icon className={`w-4 h-4 ${card.accent}`} />
            </div>
            <div className="min-w-0">
              <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400 truncate">
                {card.label}
              </div>
              <div className="text-base font-bold text-slate-900 dark:text-white leading-tight font-mono">
                {card.value}
              </div>
              <div className="text-[10px] text-slate-400 dark:text-slate-500 truncate">
                {card.sub}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
};
