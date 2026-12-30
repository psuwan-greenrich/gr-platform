import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowUpRight,
  Cpu,
  Filter,
  Search,
} from 'lucide-react';
import { usePlatform } from '../context/PlatformContext';
import type { DeviceStatus } from '../types/iiot';

export const DeviceManagementPage: React.FC = () => {
  const { projects, t } = usePlatform();
  const navigate = useNavigate();

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'ALL' | DeviceStatus>('ALL');

  const allDevices = useMemo(() => {
    return projects.flatMap((proj) =>
      proj.devices.map((dev) => ({
        device: dev,
        project: proj,
      }))
    );
  }, [projects]);

  const filtered = useMemo(() => {
    return allDevices.filter(({ device, project }) => {
      if (statusFilter !== 'ALL' && device.status !== statusFilter) return false;
      if (!search.trim()) return true;
      const q = search.toLowerCase();
      return (
        device.id.toLowerCase().includes(q) ||
        device.name.toLowerCase().includes(q) ||
        project.name.toLowerCase().includes(q) ||
        device.zone.toLowerCase().includes(q)
      );
    });
  }, [allDevices, search, statusFilter]);

  const statusBadge = (status: DeviceStatus) => {
    switch (status) {
      case 'ONLINE':
        return 'bg-emerald-500/15 text-emerald-500 border-emerald-500/30';
      case 'WARNING':
        return 'bg-amber-500/15 text-amber-500 border-amber-500/30';
      case 'CRITICAL':
      case 'OFFLINE':
        return 'bg-rose-500/15 text-rose-500 border-rose-500/30';
      default:
        return 'bg-slate-500/15 text-slate-400 border-slate-500/30';
    }
  };

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Cpu className="w-5 h-5 text-emerald-500" />
            {t.devices.title}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            {t.devices.subtitlePrefix} {allDevices.length} {t.devices.subtitleSuffix}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t.devices.searchPlaceholder}
              className="pl-9 pr-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs text-slate-900 dark:text-white focus:outline-none focus:border-emerald-500 w-60"
            />
          </div>

          <div className="flex items-center gap-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-1">
            <Filter className="w-3.5 h-3.5 text-slate-400 ml-1.5 mr-1" />
            {(['ALL', 'ONLINE', 'WARNING', 'CRITICAL', 'OFFLINE'] as const).map((st) => (
              <button
                key={st}
                onClick={() => setStatusFilter(st)}
                className={`px-2 py-1 rounded text-[11px] font-semibold transition-colors ${
                  statusFilter === st
                    ? 'bg-emerald-500 text-white'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                {st}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/60 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                <th className="py-3 px-4">{t.devices.colDevice}</th>
                <th className="py-3 px-4">{t.devices.colProjectSite}</th>
                <th className="py-3 px-4">{t.devices.colStatus}</th>
                <th className="py-3 px-4">{t.devices.colTelemetry}</th>
                <th className="py-3 px-4">{t.devices.colIpFirmware}</th>
                <th className="py-3 px-4 text-right">{t.devices.colAction}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800 text-xs">
              {filtered.map(({ device, project }) => {
                const primary = device.metrics[0];
                const secondary = device.metrics[1];
                return (
                  <tr
                    key={device.id}
                    className="hover:bg-slate-50 dark:hover:bg-slate-800/40 transition-colors"
                  >
                    <td className="py-3 px-4">
                      <div className="font-bold text-slate-900 dark:text-white">
                        {device.name}
                      </div>
                      <div className="text-[11px] text-slate-500 dark:text-slate-400">
                        {device.zone} • <span className="font-mono">{device.category}</span>
                      </div>
                    </td>
                    <td className="py-3 px-4">
                      <div className="font-medium text-slate-800 dark:text-slate-200">
                        {project.name}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        {project.province}, {project.region}
                      </div>
                    </td>
                    <td className="py-3 px-4">
                      <span
                        className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold border ${statusBadge(
                          device.status
                        )}`}
                      >
                        {device.status}
                      </span>
                    </td>
                    <td className="py-3 px-4 font-mono">
                      {primary && (
                        <div className="font-semibold text-slate-900 dark:text-white">
                          {primary.label}: {primary.value} {primary.unit}
                        </div>
                      )}
                      {secondary && (
                        <div className="text-[11px] text-slate-500">
                          {secondary.label}: {secondary.value} {secondary.unit}
                        </div>
                      )}
                    </td>
                    <td className="py-3 px-4 font-mono text-[11px] text-slate-500 dark:text-slate-400">
                      <div>{device.ipAddress}</div>
                      <div>{device.firmware}</div>
                    </td>
                    <td className="py-3 px-4 text-right">
                      <button
                        onClick={() => navigate(`/devices/${device.id}`)}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-emerald-500/10 hover:bg-emerald-500 text-emerald-600 dark:text-emerald-400 hover:text-white border border-emerald-500/25 text-[11px] font-semibold transition-all"
                      >
                        <span>{t.devices.telemetryBtn}</span>
                        <ArrowUpRight className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                );
              })}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-slate-500">
                    {t.devices.emptyState}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
