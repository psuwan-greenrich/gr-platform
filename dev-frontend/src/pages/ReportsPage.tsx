import React, { useMemo, useState } from 'react';
import {
  BarChart3,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  FileText,
  Leaf,
  X,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { usePlatform } from '../context/PlatformContext';
import { computeProjectStats } from '../data/mockIIoTData';

export const ReportsPage: React.FC = () => {
  const { projects, theme, t } = usePlatform();
  const [exportModalOpen, setExportModalOpen] = useState(false);
  const [exportSuccess, setExportSuccess] = useState<string | null>(null);

  const isDark = theme === 'dark';

  const projectChartData = useMemo(() => {
    return projects.map((p) => {
      const stats = computeProjectStats([p]);
      return {
        name: p.code,
        fullName: p.name,
        capacityKw: p.capacityKw,
        activeOutputKw: stats.totalPowerKw,
        co2OffsetKg: Number((stats.totalPowerKw * 0.48).toFixed(1)),
      };
    });
  }, [projects]);

  const totalCapacity = projects.reduce((s, p) => s + p.capacityKw, 0);
  const fleetStats = computeProjectStats(projects);
  const co2AvoidedTons = ((fleetStats.totalPowerKw * 0.48 * 24) / 1000).toFixed(2);

  const handleDownloadCsv = () => {
    const headers = [
      'Project_Code',
      'Project_Name',
      'Region',
      'Province',
      'Capacity_kW',
      'Live_Active_Output_kW',
      'Online_Devices',
      'Total_Devices',
    ];
    const rows = projects.map((p) => {
      const s = computeProjectStats([p]);
      return [
        p.code,
        `"${p.name}"`,
        p.region,
        p.province,
        p.capacityKw,
        s.totalPowerKw,
        s.onlineDevices,
        s.totalDevices,
      ].join(',');
    });
    const csv = [headers.join(','), ...rows].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `greenrich_iiot_energy_report_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    setExportSuccess('CSV telemetry report downloaded.');
  };

  const handlePrintPdf = () => {
    setExportModalOpen(false);
    window.print();
  };

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-emerald-500" />
            {t.reports.title}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            {t.reports.subtitle}
          </p>
        </div>

        <button
          onClick={() => {
            setExportSuccess(null);
            setExportModalOpen(true);
          }}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-white text-xs font-semibold shadow-sm transition-colors"
        >
          <Download className="w-4 h-4" />
          <span>{t.reports.exportBtn}</span>
        </button>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <div className="text-xs text-slate-500 dark:text-slate-400">
            {t.reports.totalInstalledCapacity}
          </div>
          <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white mt-1">
            {totalCapacity.toLocaleString()} kW
          </div>
          <div className="text-[11px] text-emerald-500 mt-1">
            {t.reports.acrossSitesPrefix} {projects.length} {t.reports.acrossSitesSuffix}
          </div>
        </div>

        <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <div className="text-xs text-slate-500 dark:text-slate-400">
            {t.reports.liveFleetOutput}
          </div>
          <div className="text-2xl font-bold font-mono text-emerald-500 mt-1">
            {fleetStats.totalPowerKw.toLocaleString()} kW
          </div>
          <div className="text-[11px] text-slate-500 mt-1">
            {Math.round((fleetStats.totalPowerKw / totalCapacity) * 100)}{t.reports.loadFactorSuffix}
          </div>
        </div>

        <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <div className="text-xs text-slate-500 dark:text-slate-400 flex items-center gap-1.5">
            <Leaf className="w-3.5 h-3.5 text-emerald-500" />
            {t.reports.co2Avoided}
          </div>
          <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white mt-1">
            {co2AvoidedTons} tCO₂e
          </div>
          <div className="text-[11px] text-slate-500 mt-1">
            {t.reports.emissionFactor}
          </div>
        </div>
      </div>

      {/* Recharts Comparison */}
      <div className="p-5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        <h2 className="text-sm font-bold text-slate-900 dark:text-white mb-4">
          {t.reports.chartTitle}
        </h2>
        <div className="h-80 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={projectChartData}>
              <CartesianGrid
                strokeDasharray="3 3"
                stroke={isDark ? '#1e293b' : '#e2e8f0'}
              />
              <XAxis
                dataKey="name"
                tick={{ fontSize: 11, fill: isDark ? '#94a3b8' : '#64748b' }}
              />
              <YAxis
                tick={{ fontSize: 11, fill: isDark ? '#94a3b8' : '#64748b' }}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: isDark ? '#0f172a' : '#ffffff',
                  borderColor: isDark ? '#334155' : '#cbd5e1',
                  borderRadius: '8px',
                  fontSize: '12px',
                }}
              />
              <Legend wrapperStyle={{ fontSize: '12px' }} />
              <Bar
                dataKey="capacityKw"
                name="Installed Capacity (kW)"
                fill="#334155"
                radius={[6, 6, 0, 0]}
              />
              <Bar
                dataKey="activeOutputKw"
                name="Live Active Output (kW)"
                fill="#10B981"
                radius={[6, 6, 0, 0]}
                isAnimationActive={false}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Export Modal */}
      {exportModalOpen && (
        <div
          className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-xs flex items-center justify-center p-4"
          onClick={() => setExportModalOpen(false)}
        >
          <div
            className="w-full max-w-md rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-2xl space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                {t.reports.modalTitle}
              </h3>
              <button
                onClick={() => setExportModalOpen(false)}
                className="p-1 text-slate-400 hover:text-slate-700 dark:hover:text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <button
                onClick={handleDownloadCsv}
                className="flex flex-col items-center gap-2 p-4 rounded-xl border border-slate-200 dark:border-slate-700 hover:border-emerald-500 bg-slate-50 dark:bg-slate-800/50 transition-all"
              >
                <FileSpreadsheet className="w-7 h-7 text-emerald-500" />
                <span className="text-xs font-bold text-slate-900 dark:text-white">
                  {t.reports.downloadCsv}
                </span>
                <span className="text-[10px] text-slate-500">{t.reports.rawSiteMetrics}</span>
              </button>

              <button
                onClick={handlePrintPdf}
                className="flex flex-col items-center gap-2 p-4 rounded-xl border border-slate-200 dark:border-slate-700 hover:border-emerald-500 bg-slate-50 dark:bg-slate-800/50 transition-all"
              >
                <FileText className="w-7 h-7 text-sky-500" />
                <span className="text-xs font-bold text-slate-900 dark:text-white">
                  {t.reports.printPdf}
                </span>
                <span className="text-[10px] text-slate-500">{t.reports.executiveSummary}</span>
              </button>
            </div>

            {exportSuccess && (
              <div className="flex items-center gap-2 text-xs text-emerald-500 font-medium">
                <CheckCircle2 className="w-4 h-4" />
                <span>{exportSuccess}</span>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
