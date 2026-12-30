import type { IncomingMessage, ServerResponse } from 'node:http';
import { Pool } from 'pg';
import { loadEnv, type Plugin } from 'vite';
import type { AlertLog, DeviceStatus, IIoTDevice, ProjectSite, TelemetryMetric } from '../src/types/iiot.js';

interface PgRow {
  time: Date | string;
  host: string | null;
  topic: string;
  data_ac_input_current: number | null;
  data_ac_input_power: number | null;
  data_ac_input_voltage: number | null;
  data_ac_output_current: number | null;
  data_ac_output_voltage: number | null;
  data_current_day_peak_power: number | null;
  data_current_day_running_time: number | null;
  data_current_water_flow: number | null;
  data_dc_bus_voltage: number | null;
  data_hours_of_operation: number | null;
  data_inverter_temperature: number | null;
  data_motor_power: number | null;
  data_output_frequency: number | null;
  data_pv_current: number | null;
  data_pv_power: number | null;
  data_pv_voltage: number | null;
  data_rotor_speed: number | null;
  location_lat: number | null;
  location_long: number | null;
}

interface PgConfig {
  host: string;
  port: number;
  user: string;
  password: string;
  database: string;
  table: string;
  offlineThresholdSec: number;
}

function getPgConfig(env: Record<string, string>): PgConfig {
  const rawTable = env.PG_TABLE || 'mqtt_consumer';
  const safeTable = /^[a-zA-Z_][a-zA-Z0-9_]*$/.test(rawTable) ? rawTable : 'mqtt_consumer';

  return {
    host: env.PG_HOST || '157.85.102.185',
    port: Number(env.PG_PORT || 5432),
    user: env.PG_USER || 'pgadmin',
    password: env.PG_PASSWORD || 'pgP@ssw0rd',
    database: env.PG_DATABASE || 'pgdb_grprjiiot',
    table: safeTable,
    offlineThresholdSec: Number(env.PG_OFFLINE_THRESHOLD_SEC || 120),
  };
}

function sendJson(res: ServerResponse, statusCode: number, payload: unknown): void {
  res.statusCode = statusCode;
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.end(JSON.stringify(payload));
}

function num(v: number | null | undefined, digits = 2): number {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return 0;
  return Number(Number(v).toFixed(digits));
}

function parseTopic(topic: string): { siteKey: string; deviceId: string } {
  const parts = topic.split('/').filter(Boolean);
  if (parts.length >= 2) {
    return {
      siteKey: parts[0],
      deviceId: parts[1],
    };
  }
  return {
    siteKey: 'default',
    deviceId: topic || 'DEVICE-01',
  };
}

function titleCase(s: string): string {
  return s
    .replace(/[-_]+/g, ' ')
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function buildMetrics(rows: PgRow[]): TelemetryMetric[] {
  const latest = rows[rows.length - 1];
  const defs: Array<{
    key: string;
    label: string;
    field: keyof PgRow;
    unit: string;
    min: number;
    max: number;
    digits?: number;
    thresholdWarn?: number;
    thresholdCrit?: number;
  }> = [
    { key: 'activePower', label: 'PV Power', field: 'data_pv_power', unit: 'kW', min: 0, max: 15, digits: 2 },
    { key: 'motorPower', label: 'Motor Power', field: 'data_motor_power', unit: 'kW', min: 0, max: 15, digits: 2 },
    { key: 'pvVoltage', label: 'PV Voltage', field: 'data_pv_voltage', unit: 'V', min: 0, max: 800, digits: 1 },
    { key: 'pvCurrent', label: 'PV Current', field: 'data_pv_current', unit: 'A', min: 0, max: 30, digits: 2 },
    { key: 'dcBusVoltage', label: 'DC Bus Voltage', field: 'data_dc_bus_voltage', unit: 'V', min: 0, max: 850, digits: 1 },
    { key: 'acOutputVoltage', label: 'AC Output Voltage', field: 'data_ac_output_voltage', unit: 'V', min: 0, max: 480, digits: 1 },
    { key: 'acOutputCurrent', label: 'AC Output Current', field: 'data_ac_output_current', unit: 'A', min: 0, max: 30, digits: 2 },
    { key: 'outputFrequency', label: 'Output Frequency', field: 'data_output_frequency', unit: 'Hz', min: 0, max: 60, digits: 2 },
    { key: 'waterFlow', label: 'Water Flow', field: 'data_current_water_flow', unit: 'm³/h', min: 0, max: 50, digits: 1 },
    { key: 'rotorSpeed', label: 'Rotor Speed', field: 'data_rotor_speed', unit: 'RPM', min: 0, max: 3600, digits: 0 },
    {
      key: 'temperature',
      label: 'Inverter Temp',
      field: 'data_inverter_temperature',
      unit: '°C',
      min: 0,
      max: 90,
      digits: 1,
      thresholdWarn: 60,
      thresholdCrit: 75,
    },
    { key: 'hoursOfOperation', label: 'Operating Hours', field: 'data_hours_of_operation', unit: 'h', min: 0, max: 10000, digits: 0 },
  ];

  return defs.map((d) => {
    const digits = d.digits ?? 2;
    const history = rows.map((r) => num(r[d.field] as number | null, digits));
    const value = num(latest[d.field] as number | null, digits);
    return {
      key: d.key,
      label: d.label,
      value,
      unit: d.unit,
      min: d.min,
      max: d.max,
      history,
      thresholdWarn: d.thresholdWarn,
      thresholdCrit: d.thresholdCrit,
    };
  });
}

function getWorstStatus(statuses: DeviceStatus[]): DeviceStatus {
  if (statuses.includes('CRITICAL')) return 'CRITICAL';
  if (statuses.includes('WARNING')) return 'WARNING';
  if (statuses.includes('OFFLINE')) return 'OFFLINE';
  return 'ONLINE';
}

function mapRowsToProjectsAndAlerts(
  rows: PgRow[],
  offlineThresholdSec: number
): { projects: ProjectSite[]; alerts: AlertLog[] } {
  const byTopic = new Map<string, PgRow[]>();
  for (const row of rows) {
    const list = byTopic.get(row.topic) ?? [];
    list.push(row);
    byTopic.set(row.topic, list);
  }

  const siteMap = new Map<
    string,
    {
      siteKey: string;
      lats: number[];
      lngs: number[];
      devices: IIoTDevice[];
    }
  >();

  const alerts: AlertLog[] = [];
  const nowMs = Date.now();

  let topicIdx = 0;
  for (const [topic, topicRows] of byTopic.entries()) {
    const { siteKey, deviceId } = parseTopic(topic);
    const projectId = `proj-pg-${siteKey}`;
    const latest = topicRows[topicRows.length - 1];
    const latestDate = new Date(latest.time);
    const ageSec = (nowMs - latestDate.getTime()) / 1000;
    const temp = latest.data_inverter_temperature ?? 0;

    let status: DeviceStatus = 'ONLINE';
    if (ageSec > offlineThresholdSec) {
      status = 'OFFLINE';
    } else if (temp >= 75) {
      status = 'CRITICAL';
    } else if (temp >= 60) {
      status = 'WARNING';
    }

    const deviceName = `${deviceId}: Solar Pump Inverter (${siteKey})`;
    const siteName = `${titleCase(siteKey)} Solar Pump Station`;

    if (status === 'OFFLINE') {
      alerts.push({
        id: `pg-offline-${deviceId}`,
        timestamp: latestDate.toLocaleString('en-GB', { hour12: false }),
        deviceId,
        deviceName,
        projectId,
        projectName: siteName,
        severity: 'CRITICAL',
        metric: 'heartbeat',
        value: `${Math.round(ageSec)}s ago`,
        threshold: `${offlineThresholdSec}s`,
        message: `No MQTT telemetry received in PostgreSQL for ${Math.round(ageSec)}s (${topic}).`,
        acknowledged: false,
      });
    } else if (status === 'CRITICAL' || status === 'WARNING') {
      alerts.push({
        id: `pg-temp-${deviceId}`,
        timestamp: latestDate.toLocaleString('en-GB', { hour12: false }),
        deviceId,
        deviceName,
        projectId,
        projectName: siteName,
        severity: status,
        metric: 'temperature',
        value: `${num(temp, 1)} °C`,
        threshold: status === 'CRITICAL' ? '75 °C' : '60 °C',
        message: `Inverter temperature reached ${num(temp, 1)} °C on ${topic}.`,
        acknowledged: false,
      });
    }

    const metrics = buildMetrics(topicRows);
    const deviceCountInSite = siteMap.get(siteKey)?.devices.length ?? 0;
    const xPercent = 28 + ((deviceCountInSite * 22) % 48);
    const yPercent = 36 + ((topicIdx * 16) % 32);

    const device: IIoTDevice = {
      id: deviceId,
      name: deviceName,
      category: 'INVERTER',
      projectId,
      status,
      xPercent,
      yPercent,
      firmware: 'MQTT/Telegraf',
      serialNumber: latest.host ? `HOST-${latest.host}` : topic,
      ipAddress: topic,
      zone: `${titleCase(siteKey)} Pump Array`,
      lastUpdated: latestDate.toLocaleTimeString('en-GB', { hour12: false }),
      metrics,
    };

    const siteEntry = siteMap.get(siteKey) ?? {
      siteKey,
      lats: [],
      lngs: [],
      devices: [],
    };
    if (typeof latest.location_lat === 'number') siteEntry.lats.push(latest.location_lat);
    if (typeof latest.location_long === 'number') siteEntry.lngs.push(latest.location_long);
    siteEntry.devices.push(device);
    siteMap.set(siteKey, siteEntry);
    topicIdx += 1;
  }

  const projects: ProjectSite[] = [];
  for (const [siteKey, entry] of siteMap.entries()) {
    const lat =
      entry.lats.length > 0
        ? entry.lats.reduce((a, b) => a + b, 0) / entry.lats.length
        : 14.0725;
    const lng =
      entry.lngs.length > 0
        ? entry.lngs.reduce((a, b) => a + b, 0) / entry.lngs.length
        : 100.6143;

    projects.push({
      id: `proj-pg-${siteKey}`,
      name: `${titleCase(siteKey)} Solar Pump Station`,
      code: `GR-PG-${siteKey.toUpperCase().slice(0, 6)}`,
      type: 'AGRO_PV',
      capacityKw: entry.devices.length * 15,
      country: 'Thailand',
      region: 'Central',
      province: 'Pathum Thani',
      district: 'Khlong Luang',
      subdistrict: 'Khlong Nueng',
      lat: Number(lat.toFixed(6)),
      lng: Number(lng.toFixed(6)),
      status: getWorstStatus(entry.devices.map((d) => d.status)),
      blueprintTheme: 'agro',
      devices: entry.devices,
    });
  }

  return { projects, alerts };
}

function attachMiddleware(
  middlewares: { use: (route: string, handler: (req: IncomingMessage, res: ServerResponse) => void) => void },
  pool: Pool,
  cfg: PgConfig
): void {
  middlewares.use('/api/pg/health', async (_req, res) => {
    try {
      const result = await pool.query<{ count: number; latest_time: Date | null }>(
        `SELECT COUNT(*)::int AS count, MAX(time) AS latest_time FROM ${cfg.table}`
      );
      const row = result.rows[0];
      sendJson(res, 200, {
        ok: true,
        host: cfg.host,
        port: cfg.port,
        database: cfg.database,
        table: cfg.table,
        rowCount: row?.count ?? 0,
        latestTime: row?.latest_time ? new Date(row.latest_time).toISOString() : null,
      });
    } catch (err) {
      const message = err instanceof Error ? err.message : 'PostgreSQL connection failed';
      sendJson(res, 500, {
        ok: false,
        host: cfg.host,
        port: cfg.port,
        database: cfg.database,
        table: cfg.table,
        error: message,
      });
    }
  });

  middlewares.use('/api/pg/telemetry', async (req, res) => {
    try {
      const url = new URL(req.url || '/', 'http://localhost');
      const rawLimit = Number(url.searchParams.get('limit') || 20);
      const limit = Math.min(100, Math.max(1, Number.isFinite(rawLimit) ? rawLimit : 20));

      const sql = `
        WITH ranked AS (
          SELECT *,
                 ROW_NUMBER() OVER (PARTITION BY topic ORDER BY time DESC) AS rn
          FROM ${cfg.table}
        )
        SELECT *
        FROM ranked
        WHERE rn <= $1
        ORDER BY topic ASC, time ASC
      `;

      const result = await pool.query<PgRow>(sql, [limit]);
      const { projects, alerts } = mapRowsToProjectsAndAlerts(
        result.rows,
        cfg.offlineThresholdSec
      );

      sendJson(res, 200, {
        ok: true,
        fetchedAt: new Date().toISOString(),
        rowCount: result.rows.length,
        projects,
        alerts,
      });
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to query PostgreSQL';
      sendJson(res, 500, {
        ok: false,
        error: message,
      });
    }
  });
}

export function pgApiPlugin(): Plugin {
  let pool: Pool | null = null;
  let cfg: PgConfig | null = null;

  const ensurePool = (mode: string) => {
    if (!pool) {
      const fileEnv = loadEnv(mode, process.cwd(), '');
      const mergedEnv = { ...fileEnv, ...(process.env as Record<string, string>) };
      cfg = getPgConfig(mergedEnv);
      pool = new Pool({
        host: cfg.host,
        port: cfg.port,
        user: cfg.user,
        password: cfg.password,
        database: cfg.database,
        max: 5,
        idleTimeoutMillis: 30000,
        connectionTimeoutMillis: 5000,
      });
      pool.on('error', (err) => {
        console.error('[greenrich-pg-api] Idle PostgreSQL client error:', err.message);
      });
    }
    return { pool, cfg: cfg! };
  };

  return {
    name: 'greenrich-pg-api',
    configureServer(server) {
      const { pool: p, cfg: c } = ensurePool(server.config.mode);
      attachMiddleware(server.middlewares, p, c);
      server.httpServer?.once('close', () => {
        void p.end();
      });
    },
    configurePreviewServer(server) {
      const { pool: p, cfg: c } = ensurePool('production');
      attachMiddleware(server.middlewares, p, c);
      server.httpServer?.once('close', () => {
        void p.end();
      });
    },
  };
}
