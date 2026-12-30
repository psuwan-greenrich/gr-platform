import { useCallback, useEffect, useState } from 'react';
import { INITIAL_PROJECTS } from '../data/mockIIoTData';
import type { AlertLog, IIoTDevice, ProjectSite, TelemetryMetric } from '../types/iiot';

export type DataSourceMode = 'postgresql' | 'demo';

function clamp(val: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, val));
}

function formatTime(): string {
  const now = new Date();
  return now.toLocaleTimeString('en-GB', { hour12: false });
}

function fluctuateMetric(metric: TelemetryMetric): TelemetryMetric {
  const span = metric.max - metric.min;
  const delta = (Math.random() - 0.49) * span * 0.015;
  const rawNext = clamp(metric.value + delta, metric.min, metric.max);
  const precision =
    metric.unit === 'W/m²' || metric.unit === 'ms'
      ? 0
      : metric.unit === 'PF' || metric.unit === 'Hz'
        ? 2
        : 1;
  const nextVal = Number(rawNext.toFixed(precision));

  const nextHistory = [...metric.history.slice(-11), nextVal];
  return {
    ...metric,
    value: nextVal,
    history: nextHistory,
  };
}

interface PgTelemetryResponse {
  ok: boolean;
  fetchedAt?: string;
  rowCount?: number;
  projects?: ProjectSite[];
  alerts?: AlertLog[];
  error?: string;
}

export function useRealtimeTelemetry(dataSource: DataSourceMode, intervalMs = 3000) {
  const [projects, setProjects] = useState<ProjectSite[]>(() =>
    dataSource === 'demo' ? INITIAL_PROJECTS : []
  );
  const [pgAlerts, setPgAlerts] = useState<AlertLog[]>([]);
  const [lastTick, setLastTick] = useState<string>(() => formatTime());
  const [wsConnected, setWsConnected] = useState<boolean>(dataSource === 'demo');
  const [pgError, setPgError] = useState<string | null>(null);
  const [pgRowCount, setPgRowCount] = useState<number>(0);

  const fetchPgTelemetry = useCallback(async (signal?: AbortSignal) => {
    try {
      const res = await fetch('/api/pg/telemetry?limit=24', { signal });
      const data = (await res.json()) as PgTelemetryResponse;
      if (!res.ok || !data.ok) {
        throw new Error(data.error || `HTTP ${res.status}`);
      }
      setProjects(data.projects ?? []);
      setPgAlerts(data.alerts ?? []);
      setPgRowCount(data.rowCount ?? 0);
      setPgError(null);
      setWsConnected(true);
      setLastTick(formatTime());
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      const message = err instanceof Error ? err.message : 'Failed to fetch PostgreSQL telemetry';
      setPgError(message);
      setWsConnected(false);
    }
  }, []);

  useEffect(() => {
    if (dataSource === 'demo') {
      setProjects(INITIAL_PROJECTS);
      setPgAlerts([]);
      setPgError(null);
      setWsConnected(true);
      setLastTick(formatTime());

      const timer = setInterval(() => {
        const nowStr = formatTime();
        setLastTick(nowStr);
        setProjects((prev) =>
          prev.map((project) => ({
            ...project,
            devices: project.devices.map((device) =>
              device.status === 'OFFLINE'
                ? device
                : {
                    ...device,
                    lastUpdated: nowStr,
                    metrics: device.metrics.map(fluctuateMetric),
                  }
            ),
          }))
        );
      }, 2000);

      return () => clearInterval(timer);
    }

    const controller = new AbortController();
    void fetchPgTelemetry(controller.signal);

    const timer = setInterval(() => {
      void fetchPgTelemetry(controller.signal);
    }, intervalMs);

    return () => {
      controller.abort();
      clearInterval(timer);
    };
  }, [dataSource, intervalMs, fetchPgTelemetry]);

  const findDeviceById = (deviceId: string): { device: IIoTDevice; project: ProjectSite } | null => {
    for (const project of projects) {
      const device = project.devices.find((d) => d.id === deviceId);
      if (device) return { device, project };
    }
    return null;
  };

  return {
    projects,
    pgAlerts,
    lastTick,
    wsConnected,
    pgError,
    pgRowCount,
    refreshNow: () => fetchPgTelemetry(),
    findDeviceById,
  };
}
