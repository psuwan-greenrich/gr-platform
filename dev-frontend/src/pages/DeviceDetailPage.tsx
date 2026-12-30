import React, { useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Activity,
  ArrowLeft,
  Cpu,
  Download,
  MapPin,
  Network,
  RefreshCw,
  Terminal,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { RtspWebPlayer } from '../components/devices/RtspWebPlayer';
import { usePlatform } from '../context/PlatformContext';

export const DeviceDetailPage: React.FC = () => {
  const { deviceId } = useParams<{ deviceId: string }>();
  const navigate = useNavigate();
  const { findDeviceById, alerts, setSelection, setMapViewMode, theme, t } = usePlatform();

  const [diagnosticMsg, setDiagnosticMsg] = useState<string | null>(null);
  const [pinging, setPinging] = useState(false);

  const found = deviceId ? findDeviceById(deviceId) : null;

  const deviceAlerts = useMemo(
    () => (deviceId ? alerts.filter((a) => a.deviceId === deviceId) : []),
    [alerts, deviceId]
  );

  if (!found) {
    return (
      <div className="p-8 max-w-3xl mx-auto text-center space-y-4">
        <div className="text-lg font-bold text-slate-900 dark:text-white">
          Device Not Found: {deviceId}
        </div>
        <button
          onClick={() => navigate('/devices')}
          className="px-4 py-2 rounded-lg bg-emerald-500 text-white text-xs font-semibold"
        >
          Return to Device Management
        </button>
      </div>
    );
  }

  const { device, project } = found;
  const isDark = theme === 'dark';

  const handlePing = () => {
    setPinging(true);
    setDiagnosticMsg(`Pinging ${device.ipAddress} via Edge MQTT Tunnel...`);
    window.setTimeout(() => {
      setPinging(false);
      const rtt = (8 + Math.random() * 14).toFixed(1);
      setDiagnosticMsg(
        `Reply from ${device.ipAddress}: bytes=64 time=${rtt}ms TTL=64 (0% packet loss)`
      );
    }, 550);
  };

  const handleExportCsv = () => {
    const header = ['Timestamp_Sample', ...device.metrics.map((m) => `${m.label} (${m.unit})`)];
    const sampleCount = device.metrics[0]?.history.length ?? 0;
    const rows = Array.from({ length: sampleCount }, (_, idx) => [
      `T-${(sampleCount - idx - 1) * 2}s`,
      ...device.metrics.map((m) => m.history[idx] ?? m.value),
    ]);
    const csv = [header, ...rows].map((r) => r.join(',')).join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${device.id}_telemetry_log.csv`;
    a.click();
    URL.revokeObjectURL(url);
    setDiagnosticMsg(`Exported ${device.id}_telemetry_log.csv (${sampleCount} samples).`);
  };

  const handleOpenOnSiteMap = () => {
    setSelection({
      country: project.country,
      region: project.region,
      province: project.province,
      district: project.district,
      subdistrict: project.subdistrict,
      projectId: project.id,
    });
    setMapViewMode('floorplan');
    navigate('/');
  };

  const statusColor =
    device.status === 'CRITICAL' || device.status === 'OFFLINE'
      ? 'bg-rose-500/15 text-rose-500 border-rose-500/30'
      : device.status === 'WARNING'
      ? 'bg-amber-500/15 text-amber-500 border-amber-500/30'
      : 'bg-emerald-500/15 text-emerald-500 border-emerald-500/30';

  const chartColors = ['#10B981', '#38BDF8', '#F59E0B', '#A855F7'];

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <button
              onClick={() => navigate('/devices')}
              className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-emerald-500 transition-colors"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>{t.devices.allDevices}</span>
            </button>
            <span className="text-slate-400">/</span>
            <span className="text-xs font-mono text-slate-500">{device.id}</span>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-xl font-bold text-slate-900 dark:text-white">
              {device.name}
            </h1>
            <span
              className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${statusColor}`}
            >
              {device.status}
            </span>
          </div>
          <div className="text-xs text-slate-500 dark:text-slate-400 flex flex-wrap items-center gap-2">
            <MapPin className="w-3.5 h-3.5 text-emerald-500" />
            <span>
              {project.country} &gt; {project.region} &gt; {project.province} &gt;{' '}
              {project.name} ({device.zone})
            </span>
          </div>
        </div>

        {/* Diagnostic Actions */}
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={handleOpenOnSiteMap}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:border-emerald-500/50 transition-colors"
          >
            <MapPin className="w-3.5 h-3.5 text-emerald-500" />
            <span>{t.devices.locateOnFloorplan}</span>
          </button>
          <button
            onClick={handlePing}
            disabled={pinging}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:border-emerald-500/50 transition-colors"
          >
            <Network className={`w-3.5 h-3.5 text-sky-500 ${pinging ? 'animate-spin' : ''}`} />
            <span>{t.devices.pingDevice}</span>
          </button>
          <button
            onClick={() =>
              setDiagnosticMsg(
                `Soft diagnostic reboot command queued for ${device.id} (MQTT QoS 1).`
              )
            }
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:border-amber-500/50 transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5 text-amber-500" />
            <span>{t.devices.diagnosticSync}</span>
          </button>
          <button
            onClick={handleExportCsv}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-white text-xs font-semibold transition-colors shadow-xs"
          >
            <Download className="w-3.5 h-3.5" />
            <span>{t.devices.exportDeviceLog}</span>
          </button>
        </div>
      </div>

      {diagnosticMsg && (
        <div className="flex items-center gap-2.5 px-4 py-2.5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-xs font-mono text-emerald-700 dark:text-emerald-300">
          <Terminal className="w-4 h-4 shrink-0" />
          <span>{diagnosticMsg}</span>
        </div>
      )}

      {/* RTSP Camera Web Player */}
      {device.rtspUrl && (
        <RtspWebPlayer
          device={device}
          project={project}
          onDiagnosticMessage={setDiagnosticMsg}
        />
      )}

      {/* Hardware Specs Grid */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {[
          { label: t.devices.category, value: device.category },
          { label: t.devices.serialNumber, value: device.serialNumber },
          { label: t.devices.firmwareVersion, value: device.firmware },
          { label: t.devices.edgeIpAddress, value: device.ipAddress },
          { label: t.devices.lastTelemetry, value: device.lastUpdated },
        ].map((spec) => (
          <div
            key={spec.label}
            className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900"
          >
            <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
              {spec.label}
            </div>
            <div className="text-xs font-bold font-mono text-slate-900 dark:text-white mt-1 truncate">
              {spec.value}
            </div>
          </div>
        ))}
      </div>

      {/* Live Recharts Time-Series Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {device.metrics.map((metric, idx) => {
          const color = chartColors[idx % chartColors.length];
          const data = metric.history.map((val, i) => ({
            time: `-${(metric.history.length - 1 - i) * 2}s`,
            value: val,
          }));

          return (
            <div
              key={metric.key}
              className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xs"
            >
              <div className="flex items-center justify-between mb-3">
                <div>
                  <div className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                    {metric.label}
                  </div>
                  <div className="text-lg font-bold font-mono text-slate-900 dark:text-white">
                    {metric.value}{' '}
                    <span className="text-xs font-normal text-slate-400">
                      {metric.unit}
                    </span>
                  </div>
                </div>
                <Activity className="w-4 h-4 text-emerald-500" />
              </div>

              <div className="h-48 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data}>
                    <defs>
                      <linearGradient id={`grad-${metric.key}`} x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor={color} stopOpacity={0.35} />
                        <stop offset="95%" stopColor={color} stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid
                      strokeDasharray="3 3"
                      stroke={isDark ? '#1e293b' : '#e2e8f0'}
                    />
                    <XAxis
                      dataKey="time"
                      tick={{ fontSize: 10, fill: isDark ? '#94a3b8' : '#64748b' }}
                    />
                    <YAxis
                      domain={['auto', 'auto']}
                      tick={{ fontSize: 10, fill: isDark ? '#94a3b8' : '#64748b' }}
                      width={44}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: isDark ? '#0f172a' : '#ffffff',
                        borderColor: isDark ? '#334155' : '#cbd5e1',
                        borderRadius: '8px',
                        fontSize: '12px',
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="value"
                      stroke={color}
                      strokeWidth={2}
                      fillOpacity={1}
                      fill={`url(#grad-${metric.key})`}
                      isAnimationActive={false}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          );
        })}
      </div>

      {/* Device Status & Alert History */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 space-y-3">
        <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
          <Cpu className="w-4 h-4 text-emerald-500" />
          <span>{t.devices.recentLogs}</span>
        </div>

        {deviceAlerts.length === 0 ? (
          <div className="text-xs text-slate-500 py-4">
            {t.devices.noDeviceLogs}
          </div>
        ) : (
          <div className="divide-y divide-slate-200 dark:divide-slate-800 text-xs">
            {deviceAlerts.map((log) => (
              <div key={log.id} className="py-2.5 flex items-center justify-between gap-4">
                <div>
                  <span className="font-mono text-slate-400 mr-2">{log.timestamp}</span>
                  <span className="font-semibold text-slate-800 dark:text-slate-200">
                    {log.message}
                  </span>
                </div>
                <span
                  className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                    log.severity === 'CRITICAL'
                      ? 'bg-rose-500/15 text-rose-500 border-rose-500/30'
                      : log.severity === 'WARNING'
                      ? 'bg-amber-500/15 text-amber-500 border-amber-500/30'
                      : 'bg-sky-500/15 text-sky-500 border-sky-500/30'
                  }`}
                >
                  {log.severity}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
