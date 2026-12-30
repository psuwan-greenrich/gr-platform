import { mkdirSync } from 'node:fs';
import { dirname } from 'node:path';
import { randomUUID } from 'node:crypto';
import { DatabaseSync } from 'node:sqlite';
import { Pool } from 'pg';
import type {
  AlertCategory,
  AlertSeverity,
  DeliveryLogRecord,
  DeliveryStatus,
  IncidentRecord,
  IncidentStatus,
  IncomingAlert,
  StoredAlertRecord,
} from '../types/alert.js';

export interface ListIncidentsFilter {
  status?: IncidentStatus;
  category?: AlertCategory;
  severity?: AlertSeverity;
  limit?: number;
  offset?: number;
}

export interface IncidentDetail {
  incident: IncidentRecord;
  alerts: StoredAlertRecord[];
  deliveries: DeliveryLogRecord[];
}

export interface DlqRecord {
  id: string;
  incident_id: string;
  event_id: string;
  channel: string;
  adapter: string;
  payload: Record<string, unknown>;
  error: string;
  attempts: number;
  created_at: string;
}

export interface AlertStore {
  init(): Promise<void>;
  ping(): Promise<boolean>;
  close(): Promise<void>;

  hasEventId(eventId: string): Promise<boolean>;
  recordAlert(alert: IncomingAlert, incidentId: string, deduped: boolean): Promise<void>;

  findOpenIncident(groupKey: string): Promise<IncidentRecord | null>;
  findIncidentById(id: string): Promise<IncidentRecord | null>;
  createIncident(input: {
    group_key: string;
    alert: IncomingAlert;
    last_notified_at: string | null;
  }): Promise<IncidentRecord>;
  updateIncidentOccurrence(input: {
    id: string;
    alert: IncomingAlert;
    last_notified_at?: string | null;
  }): Promise<IncidentRecord>;
  resolveIncident(id: string, resolvedAt: string, latestEventId: string): Promise<IncidentRecord | null>;
  acknowledgeIncident(id: string, acknowledgedBy?: string): Promise<IncidentRecord | null>;

  listIncidents(filter?: ListIncidentsFilter): Promise<IncidentRecord[]>;
  getIncidentDetail(id: string): Promise<IncidentDetail | null>;

  recordDelivery(input: {
    incident_id: string;
    event_id: string;
    channel: string;
    adapter: string;
    status: DeliveryStatus;
    attempts: number;
    last_error?: string | null;
  }): Promise<DeliveryLogRecord>;

  recordDlq(input: {
    incident_id: string;
    event_id: string;
    channel: string;
    adapter: string;
    payload: Record<string, unknown>;
    error: string;
    attempts: number;
  }): Promise<DlqRecord>;

  listDlq(limit?: number): Promise<DlqRecord[]>;
}

const SQLITE_SCHEMA = `
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS incidents (
  id TEXT PRIMARY KEY,
  group_key TEXT NOT NULL,
  source TEXT NOT NULL,
  device_id TEXT NOT NULL,
  category TEXT NOT NULL,
  event_type TEXT NOT NULL,
  severity TEXT NOT NULL,
  status TEXT NOT NULL,
  occurrence_count INTEGER NOT NULL DEFAULT 1,
  first_seen_at TEXT NOT NULL,
  last_seen_at TEXT NOT NULL,
  last_notified_at TEXT,
  resolved_at TEXT,
  acknowledged_at TEXT,
  acknowledged_by TEXT,
  latest_event_id TEXT NOT NULL,
  message TEXT NOT NULL,
  metadata TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_incidents_group_status ON incidents (group_key, status);
CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents (status, last_seen_at DESC);

CREATE TABLE IF NOT EXISTS alerts (
  event_id TEXT PRIMARY KEY,
  incident_id TEXT NOT NULL,
  source TEXT NOT NULL,
  category TEXT NOT NULL,
  event_type TEXT NOT NULL,
  severity TEXT NOT NULL,
  timestamp TEXT NOT NULL,
  device_id TEXT NOT NULL,
  message TEXT NOT NULL,
  metadata TEXT NOT NULL DEFAULT '{}',
  received_at TEXT NOT NULL,
  deduped INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_alerts_incident ON alerts (incident_id, received_at DESC);

CREATE TABLE IF NOT EXISTS delivery_logs (
  id TEXT PRIMARY KEY,
  incident_id TEXT NOT NULL,
  event_id TEXT NOT NULL,
  channel TEXT NOT NULL,
  adapter TEXT NOT NULL,
  status TEXT NOT NULL,
  attempts INTEGER NOT NULL,
  last_error TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_delivery_incident ON delivery_logs (incident_id, created_at DESC);

CREATE TABLE IF NOT EXISTS dead_letter_queue (
  id TEXT PRIMARY KEY,
  incident_id TEXT NOT NULL,
  event_id TEXT NOT NULL,
  channel TEXT NOT NULL,
  adapter TEXT NOT NULL,
  payload TEXT NOT NULL,
  error TEXT NOT NULL,
  attempts INTEGER NOT NULL,
  created_at TEXT NOT NULL
);
`;

function parseJsonObject(raw: unknown): Record<string, unknown> {
  if (typeof raw === 'object' && raw !== null && !Array.isArray(raw)) {
    return raw as Record<string, unknown>;
  }
  if (typeof raw === 'string') {
    try {
      const parsed = JSON.parse(raw);
      return typeof parsed === 'object' && parsed !== null ? parsed : {};
    } catch {
      return {};
    }
  }
  return {};
}

function mapIncidentRow(row: Record<string, unknown>): IncidentRecord {
  return {
    id: String(row.id),
    group_key: String(row.group_key),
    source: String(row.source),
    device_id: String(row.device_id),
    category: row.category as AlertCategory,
    event_type: String(row.event_type),
    severity: row.severity as AlertSeverity,
    status: row.status as IncidentStatus,
    occurrence_count: Number(row.occurrence_count),
    first_seen_at: String(row.first_seen_at),
    last_seen_at: String(row.last_seen_at),
    last_notified_at: row.last_notified_at ? String(row.last_notified_at) : null,
    resolved_at: row.resolved_at ? String(row.resolved_at) : null,
    acknowledged_at: row.acknowledged_at ? String(row.acknowledged_at) : null,
    acknowledged_by: row.acknowledged_by ? String(row.acknowledged_by) : null,
    latest_event_id: String(row.latest_event_id),
    message: String(row.message),
    metadata: parseJsonObject(row.metadata),
  };
}

export class SqliteAlertStore implements AlertStore {
  private db: DatabaseSync;

  constructor(private readonly dbPath: string) {
    if (dbPath !== ':memory:') {
      mkdirSync(dirname(dbPath), { recursive: true });
    }
    this.db = new DatabaseSync(dbPath);
  }

  async init(): Promise<void> {
    this.db.exec(SQLITE_SCHEMA);
  }

  async ping(): Promise<boolean> {
    const row = this.db.prepare('SELECT 1 AS ok').get() as { ok?: number } | undefined;
    return row?.ok === 1;
  }

  async close(): Promise<void> {
    this.db.close();
  }

  async hasEventId(eventId: string): Promise<boolean> {
    const row = this.db
      .prepare('SELECT 1 AS found FROM alerts WHERE event_id = ? LIMIT 1')
      .get(eventId) as { found?: number } | undefined;
    return row?.found === 1;
  }

  async recordAlert(alert: IncomingAlert, incidentId: string, deduped: boolean): Promise<void> {
    const now = new Date().toISOString();
    this.db
      .prepare(
        `INSERT OR IGNORE INTO alerts
         (event_id, incident_id, source, category, event_type, severity, timestamp, device_id, message, metadata, received_at, deduped)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
      )
      .run(
        alert.event_id,
        incidentId,
        alert.source,
        alert.category,
        alert.event_type,
        alert.severity,
        alert.timestamp,
        alert.device_id,
        alert.message,
        JSON.stringify(alert.metadata ?? {}),
        now,
        deduped ? 1 : 0
      );
  }

  async findOpenIncident(groupKey: string): Promise<IncidentRecord | null> {
    const row = this.db
      .prepare(
        `SELECT * FROM incidents
         WHERE group_key = ? AND status IN ('active', 'acknowledged')
         ORDER BY last_seen_at DESC
         LIMIT 1`
      )
      .get(groupKey) as Record<string, unknown> | undefined;
    return row ? mapIncidentRow(row) : null;
  }

  async findIncidentById(id: string): Promise<IncidentRecord | null> {
    const row = this.db
      .prepare('SELECT * FROM incidents WHERE id = ? LIMIT 1')
      .get(id) as Record<string, unknown> | undefined;
    return row ? mapIncidentRow(row) : null;
  }

  async createIncident(input: {
    group_key: string;
    alert: IncomingAlert;
    last_notified_at: string | null;
  }): Promise<IncidentRecord> {
    const id = randomUUID();
    const { alert, group_key, last_notified_at } = input;
    const now = new Date().toISOString();

    this.db
      .prepare(
        `INSERT INTO incidents
         (id, group_key, source, device_id, category, event_type, severity, status, occurrence_count,
          first_seen_at, last_seen_at, last_notified_at, resolved_at, acknowledged_at, acknowledged_by,
          latest_event_id, message, metadata)
         VALUES (?, ?, ?, ?, ?, ?, ?, 'active', 1, ?, ?, ?, NULL, NULL, NULL, ?, ?, ?)`
      )
      .run(
        id,
        group_key,
        alert.source,
        alert.device_id,
        alert.category,
        alert.event_type,
        alert.severity,
        now,
        now,
        last_notified_at,
        alert.event_id,
        alert.message,
        JSON.stringify(alert.metadata ?? {})
      );

    return (await this.findIncidentById(id))!;
  }

  async updateIncidentOccurrence(input: {
    id: string;
    alert: IncomingAlert;
    last_notified_at?: string | null;
  }): Promise<IncidentRecord> {
    const now = new Date().toISOString();
    const { id, alert, last_notified_at } = input;

    if (last_notified_at !== undefined) {
      this.db
        .prepare(
          `UPDATE incidents
           SET occurrence_count = occurrence_count + 1,
               last_seen_at = ?,
               last_notified_at = ?,
               severity = ?,
               latest_event_id = ?,
               message = ?,
               metadata = ?
           WHERE id = ?`
        )
        .run(
          now,
          last_notified_at,
          alert.severity,
          alert.event_id,
          alert.message,
          JSON.stringify(alert.metadata ?? {}),
          id
        );
    } else {
      this.db
        .prepare(
          `UPDATE incidents
           SET occurrence_count = occurrence_count + 1,
               last_seen_at = ?,
               severity = ?,
               latest_event_id = ?,
               message = ?,
               metadata = ?
           WHERE id = ?`
        )
        .run(
          now,
          alert.severity,
          alert.event_id,
          alert.message,
          JSON.stringify(alert.metadata ?? {}),
          id
        );
    }

    return (await this.findIncidentById(id))!;
  }

  async resolveIncident(
    id: string,
    resolvedAt: string,
    latestEventId: string
  ): Promise<IncidentRecord | null> {
    this.db
      .prepare(
        `UPDATE incidents
         SET status = 'resolved',
             resolved_at = ?,
             last_seen_at = ?,
             latest_event_id = ?
         WHERE id = ?`
      )
      .run(resolvedAt, resolvedAt, latestEventId, id);

    return this.findIncidentById(id);
  }

  async acknowledgeIncident(id: string, acknowledgedBy = 'operator'): Promise<IncidentRecord | null> {
    const existing = await this.findIncidentById(id);
    if (!existing) return null;
    const now = new Date().toISOString();

    this.db
      .prepare(
        `UPDATE incidents
         SET status = CASE WHEN status = 'resolved' THEN 'resolved' ELSE 'acknowledged' END,
             acknowledged_at = COALESCE(acknowledged_at, ?),
             acknowledged_by = COALESCE(acknowledged_by, ?)
         WHERE id = ?`
      )
      .run(now, acknowledgedBy, id);

    return this.findIncidentById(id);
  }

  async listIncidents(filter: ListIncidentsFilter = {}): Promise<IncidentRecord[]> {
    const clauses: string[] = [];
    const params: Array<string | number> = [];

    if (filter.status) {
      clauses.push('status = ?');
      params.push(filter.status);
    }
    if (filter.category) {
      clauses.push('category = ?');
      params.push(filter.category);
    }
    if (filter.severity) {
      clauses.push('severity = ?');
      params.push(filter.severity);
    }

    const where = clauses.length ? `WHERE ${clauses.join(' AND ')}` : '';
    const limit = Math.min(200, Math.max(1, filter.limit ?? 50));
    const offset = Math.max(0, filter.offset ?? 0);

    const rows = this.db
      .prepare(`SELECT * FROM incidents ${where} ORDER BY last_seen_at DESC LIMIT ? OFFSET ?`)
      .all(...params, limit, offset) as Array<Record<string, unknown>>;

    return rows.map(mapIncidentRow);
  }

  async getIncidentDetail(id: string): Promise<IncidentDetail | null> {
    const incident = await this.findIncidentById(id);
    if (!incident) return null;

    const alertRows = this.db
      .prepare('SELECT * FROM alerts WHERE incident_id = ? ORDER BY received_at DESC LIMIT 50')
      .all(id) as Array<Record<string, unknown>>;

    const deliveryRows = this.db
      .prepare('SELECT * FROM delivery_logs WHERE incident_id = ? ORDER BY created_at DESC LIMIT 50')
      .all(id) as Array<Record<string, unknown>>;

    return {
      incident,
      alerts: alertRows.map((r) => ({
        event_id: String(r.event_id),
        incident_id: String(r.incident_id),
        source: String(r.source),
        category: r.category as AlertCategory,
        event_type: String(r.event_type),
        severity: r.severity as AlertSeverity,
        timestamp: String(r.timestamp),
        device_id: String(r.device_id),
        message: String(r.message),
        metadata: parseJsonObject(r.metadata),
        received_at: String(r.received_at),
        deduped: Boolean(r.deduped),
      })),
      deliveries: deliveryRows.map((r) => ({
        id: String(r.id),
        incident_id: String(r.incident_id),
        event_id: String(r.event_id),
        channel: String(r.channel),
        adapter: String(r.adapter),
        status: r.status as DeliveryStatus,
        attempts: Number(r.attempts),
        last_error: r.last_error ? String(r.last_error) : null,
        created_at: String(r.created_at),
        updated_at: String(r.updated_at),
      })),
    };
  }

  async recordDelivery(input: {
    incident_id: string;
    event_id: string;
    channel: string;
    adapter: string;
    status: DeliveryStatus;
    attempts: number;
    last_error?: string | null;
  }): Promise<DeliveryLogRecord> {
    const id = randomUUID();
    const now = new Date().toISOString();
    this.db
      .prepare(
        `INSERT INTO delivery_logs
         (id, incident_id, event_id, channel, adapter, status, attempts, last_error, created_at, updated_at)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
      )
      .run(
        id,
        input.incident_id,
        input.event_id,
        input.channel,
        input.adapter,
        input.status,
        input.attempts,
        input.last_error ?? null,
        now,
        now
      );

    return {
      id,
      incident_id: input.incident_id,
      event_id: input.event_id,
      channel: input.channel,
      adapter: input.adapter,
      status: input.status,
      attempts: input.attempts,
      last_error: input.last_error ?? null,
      created_at: now,
      updated_at: now,
    };
  }

  async recordDlq(input: {
    incident_id: string;
    event_id: string;
    channel: string;
    adapter: string;
    payload: Record<string, unknown>;
    error: string;
    attempts: number;
  }): Promise<DlqRecord> {
    const id = randomUUID();
    const now = new Date().toISOString();
    this.db
      .prepare(
        `INSERT INTO dead_letter_queue
         (id, incident_id, event_id, channel, adapter, payload, error, attempts, created_at)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`
      )
      .run(
        id,
        input.incident_id,
        input.event_id,
        input.channel,
        input.adapter,
        JSON.stringify(input.payload),
        input.error,
        input.attempts,
        now
      );

    return {
      id,
      incident_id: input.incident_id,
      event_id: input.event_id,
      channel: input.channel,
      adapter: input.adapter,
      payload: input.payload,
      error: input.error,
      attempts: input.attempts,
      created_at: now,
    };
  }

  async listDlq(limit = 50): Promise<DlqRecord[]> {
    const rows = this.db
      .prepare('SELECT * FROM dead_letter_queue ORDER BY created_at DESC LIMIT ?')
      .all(limit) as Array<Record<string, unknown>>;

    return rows.map((r) => ({
      id: String(r.id),
      incident_id: String(r.incident_id),
      event_id: String(r.event_id),
      channel: String(r.channel),
      adapter: String(r.adapter),
      payload: parseJsonObject(r.payload),
      error: String(r.error),
      attempts: Number(r.attempts),
      created_at: String(r.created_at),
    }));
  }
}

const POSTGRES_SCHEMA = `
CREATE TABLE IF NOT EXISTS notify_incidents (
  id TEXT PRIMARY KEY,
  group_key TEXT NOT NULL,
  source TEXT NOT NULL,
  device_id TEXT NOT NULL,
  category TEXT NOT NULL,
  event_type TEXT NOT NULL,
  severity TEXT NOT NULL,
  status TEXT NOT NULL,
  occurrence_count INTEGER NOT NULL DEFAULT 1,
  first_seen_at TIMESTAMPTZ NOT NULL,
  last_seen_at TIMESTAMPTZ NOT NULL,
  last_notified_at TIMESTAMPTZ,
  resolved_at TIMESTAMPTZ,
  acknowledged_at TIMESTAMPTZ,
  acknowledged_by TEXT,
  latest_event_id TEXT NOT NULL,
  message TEXT NOT NULL,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_notify_incidents_group_status ON notify_incidents (group_key, status);

CREATE TABLE IF NOT EXISTS notify_alerts (
  event_id TEXT PRIMARY KEY,
  incident_id TEXT NOT NULL,
  source TEXT NOT NULL,
  category TEXT NOT NULL,
  event_type TEXT NOT NULL,
  severity TEXT NOT NULL,
  timestamp TEXT NOT NULL,
  device_id TEXT NOT NULL,
  message TEXT NOT NULL,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  received_at TIMESTAMPTZ NOT NULL,
  deduped BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS notify_delivery_logs (
  id TEXT PRIMARY KEY,
  incident_id TEXT NOT NULL,
  event_id TEXT NOT NULL,
  channel TEXT NOT NULL,
  adapter TEXT NOT NULL,
  status TEXT NOT NULL,
  attempts INTEGER NOT NULL,
  last_error TEXT,
  created_at TIMESTAMPTZ NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS notify_dead_letter_queue (
  id TEXT PRIMARY KEY,
  incident_id TEXT NOT NULL,
  event_id TEXT NOT NULL,
  channel TEXT NOT NULL,
  adapter TEXT NOT NULL,
  payload JSONB NOT NULL,
  error TEXT NOT NULL,
  attempts INTEGER NOT NULL,
  created_at TIMESTAMPTZ NOT NULL
);
`;

export class PostgresAlertStore implements AlertStore {
  private pool: Pool;

  constructor(connectionString: string) {
    this.pool = new Pool({ connectionString, max: 10, connectionTimeoutMillis: 5000 });
  }

  async init(): Promise<void> {
    await this.pool.query(POSTGRES_SCHEMA);
  }

  async ping(): Promise<boolean> {
    const res = await this.pool.query('SELECT 1 AS ok');
    return res.rows[0]?.ok === 1;
  }

  async close(): Promise<void> {
    await this.pool.end();
  }

  async hasEventId(eventId: string): Promise<boolean> {
    const res = await this.pool.query('SELECT 1 AS found FROM notify_alerts WHERE event_id = $1 LIMIT 1', [
      eventId,
    ]);
    return res.rowCount === 1;
  }

  async recordAlert(alert: IncomingAlert, incidentId: string, deduped: boolean): Promise<void> {
    await this.pool.query(
      `INSERT INTO notify_alerts
       (event_id, incident_id, source, category, event_type, severity, timestamp, device_id, message, metadata, received_at, deduped)
       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,NOW(),$11)
       ON CONFLICT (event_id) DO NOTHING`,
      [
        alert.event_id,
        incidentId,
        alert.source,
        alert.category,
        alert.event_type,
        alert.severity,
        alert.timestamp,
        alert.device_id,
        alert.message,
        JSON.stringify(alert.metadata ?? {}),
        deduped,
      ]
    );
  }

  async findOpenIncident(groupKey: string): Promise<IncidentRecord | null> {
    const res = await this.pool.query(
      `SELECT * FROM notify_incidents
       WHERE group_key = $1 AND status IN ('active', 'acknowledged')
       ORDER BY last_seen_at DESC
       LIMIT 1`,
      [groupKey]
    );
    return res.rows[0] ? mapIncidentRow(res.rows[0]) : null;
  }

  async findIncidentById(id: string): Promise<IncidentRecord | null> {
    const res = await this.pool.query('SELECT * FROM notify_incidents WHERE id = $1 LIMIT 1', [id]);
    return res.rows[0] ? mapIncidentRow(res.rows[0]) : null;
  }

  async createIncident(input: {
    group_key: string;
    alert: IncomingAlert;
    last_notified_at: string | null;
  }): Promise<IncidentRecord> {
    const id = randomUUID();
    const { alert, group_key, last_notified_at } = input;
    const res = await this.pool.query(
      `INSERT INTO notify_incidents
       (id, group_key, source, device_id, category, event_type, severity, status, occurrence_count,
        first_seen_at, last_seen_at, last_notified_at, latest_event_id, message, metadata)
       VALUES ($1,$2,$3,$4,$5,$6,$7,'active',1,NOW(),NOW(),$8,$9,$10,$11)
       RETURNING *`,
      [
        id,
        group_key,
        alert.source,
        alert.device_id,
        alert.category,
        alert.event_type,
        alert.severity,
        last_notified_at,
        alert.event_id,
        alert.message,
        JSON.stringify(alert.metadata ?? {}),
      ]
    );
    return mapIncidentRow(res.rows[0]);
  }

  async updateIncidentOccurrence(input: {
    id: string;
    alert: IncomingAlert;
    last_notified_at?: string | null;
  }): Promise<IncidentRecord> {
    const { id, alert, last_notified_at } = input;
    const res =
      last_notified_at !== undefined
        ? await this.pool.query(
            `UPDATE notify_incidents
             SET occurrence_count = occurrence_count + 1,
                 last_seen_at = NOW(),
                 last_notified_at = $2,
                 severity = $3,
                 latest_event_id = $4,
                 message = $5,
                 metadata = $6
             WHERE id = $1
             RETURNING *`,
            [
              id,
              last_notified_at,
              alert.severity,
              alert.event_id,
              alert.message,
              JSON.stringify(alert.metadata ?? {}),
            ]
          )
        : await this.pool.query(
            `UPDATE notify_incidents
             SET occurrence_count = occurrence_count + 1,
                 last_seen_at = NOW(),
                 severity = $2,
                 latest_event_id = $3,
                 message = $4,
                 metadata = $5
             WHERE id = $1
             RETURNING *`,
            [
              id,
              alert.severity,
              alert.event_id,
              alert.message,
              JSON.stringify(alert.metadata ?? {}),
            ]
          );

    return mapIncidentRow(res.rows[0]);
  }

  async resolveIncident(
    id: string,
    resolvedAt: string,
    latestEventId: string
  ): Promise<IncidentRecord | null> {
    const res = await this.pool.query(
      `UPDATE notify_incidents
       SET status = 'resolved',
           resolved_at = $2,
           last_seen_at = $2,
           latest_event_id = $3
       WHERE id = $1
       RETURNING *`,
      [id, resolvedAt, latestEventId]
    );
    return res.rows[0] ? mapIncidentRow(res.rows[0]) : null;
  }

  async acknowledgeIncident(id: string, acknowledgedBy = 'operator'): Promise<IncidentRecord | null> {
    const res = await this.pool.query(
      `UPDATE notify_incidents
       SET status = CASE WHEN status = 'resolved' THEN 'resolved' ELSE 'acknowledged' END,
           acknowledged_at = COALESCE(acknowledged_at, NOW()),
           acknowledged_by = COALESCE(acknowledged_by, $2)
       WHERE id = $1
       RETURNING *`,
      [id, acknowledgedBy]
    );
    return res.rows[0] ? mapIncidentRow(res.rows[0]) : null;
  }

  async listIncidents(filter: ListIncidentsFilter = {}): Promise<IncidentRecord[]> {
    const clauses: string[] = [];
    const params: Array<string | number> = [];

    if (filter.status) {
      params.push(filter.status);
      clauses.push(`status = $${params.length}`);
    }
    if (filter.category) {
      params.push(filter.category);
      clauses.push(`category = $${params.length}`);
    }
    if (filter.severity) {
      params.push(filter.severity);
      clauses.push(`severity = $${params.length}`);
    }

    const where = clauses.length ? `WHERE ${clauses.join(' AND ')}` : '';
    const limit = Math.min(200, Math.max(1, filter.limit ?? 50));
    const offset = Math.max(0, filter.offset ?? 0);

    params.push(limit, offset);
    const res = await this.pool.query(
      `SELECT * FROM notify_incidents ${where} ORDER BY last_seen_at DESC LIMIT $${params.length - 1} OFFSET $${params.length}`,
      params
    );
    return res.rows.map(mapIncidentRow);
  }

  async getIncidentDetail(id: string): Promise<IncidentDetail | null> {
    const incident = await this.findIncidentById(id);
    if (!incident) return null;

    const alertsRes = await this.pool.query(
      'SELECT * FROM notify_alerts WHERE incident_id = $1 ORDER BY received_at DESC LIMIT 50',
      [id]
    );
    const delRes = await this.pool.query(
      'SELECT * FROM notify_delivery_logs WHERE incident_id = $1 ORDER BY created_at DESC LIMIT 50',
      [id]
    );

    return {
      incident,
      alerts: alertsRes.rows.map((r) => ({
        event_id: String(r.event_id),
        incident_id: String(r.incident_id),
        source: String(r.source),
        category: r.category as AlertCategory,
        event_type: String(r.event_type),
        severity: r.severity as AlertSeverity,
        timestamp: String(r.timestamp),
        device_id: String(r.device_id),
        message: String(r.message),
        metadata: parseJsonObject(r.metadata),
        received_at: String(r.received_at),
        deduped: Boolean(r.deduped),
      })),
      deliveries: delRes.rows.map((r) => ({
        id: String(r.id),
        incident_id: String(r.incident_id),
        event_id: String(r.event_id),
        channel: String(r.channel),
        adapter: String(r.adapter),
        status: r.status as DeliveryStatus,
        attempts: Number(r.attempts),
        last_error: r.last_error ? String(r.last_error) : null,
        created_at: String(r.created_at),
        updated_at: String(r.updated_at),
      })),
    };
  }

  async recordDelivery(input: {
    incident_id: string;
    event_id: string;
    channel: string;
    adapter: string;
    status: DeliveryStatus;
    attempts: number;
    last_error?: string | null;
  }): Promise<DeliveryLogRecord> {
    const id = randomUUID();
    const res = await this.pool.query(
      `INSERT INTO notify_delivery_logs
       (id, incident_id, event_id, channel, adapter, status, attempts, last_error, created_at, updated_at)
       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,NOW(),NOW())
       RETURNING *`,
      [
        id,
        input.incident_id,
        input.event_id,
        input.channel,
        input.adapter,
        input.status,
        input.attempts,
        input.last_error ?? null,
      ]
    );
    const r = res.rows[0];
    return {
      id: String(r.id),
      incident_id: String(r.incident_id),
      event_id: String(r.event_id),
      channel: String(r.channel),
      adapter: String(r.adapter),
      status: r.status as DeliveryStatus,
      attempts: Number(r.attempts),
      last_error: r.last_error ? String(r.last_error) : null,
      created_at: String(r.created_at),
      updated_at: String(r.updated_at),
    };
  }

  async recordDlq(input: {
    incident_id: string;
    event_id: string;
    channel: string;
    adapter: string;
    payload: Record<string, unknown>;
    error: string;
    attempts: number;
  }): Promise<DlqRecord> {
    const id = randomUUID();
    const res = await this.pool.query(
      `INSERT INTO notify_dead_letter_queue
       (id, incident_id, event_id, channel, adapter, payload, error, attempts, created_at)
       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,NOW())
       RETURNING *`,
      [
        id,
        input.incident_id,
        input.event_id,
        input.channel,
        input.adapter,
        JSON.stringify(input.payload),
        input.error,
        input.attempts,
      ]
    );
    const r = res.rows[0];
    return {
      id: String(r.id),
      incident_id: String(r.incident_id),
      event_id: String(r.event_id),
      channel: String(r.channel),
      adapter: String(r.adapter),
      payload: parseJsonObject(r.payload),
      error: String(r.error),
      attempts: Number(r.attempts),
      created_at: String(r.created_at),
    };
  }

  async listDlq(limit = 50): Promise<DlqRecord[]> {
    const res = await this.pool.query(
      'SELECT * FROM notify_dead_letter_queue ORDER BY created_at DESC LIMIT $1',
      [limit]
    );
    return res.rows.map((r) => ({
      id: String(r.id),
      incident_id: String(r.incident_id),
      event_id: String(r.event_id),
      channel: String(r.channel),
      adapter: String(r.adapter),
      payload: parseJsonObject(r.payload),
      error: String(r.error),
      attempts: Number(r.attempts),
      created_at: String(r.created_at),
    }));
  }
}
