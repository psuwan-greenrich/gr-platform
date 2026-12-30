import { z } from 'zod';

export const AlertCategorySchema = z.enum(['intrusion', 'power', 'camera', 'system']);
export type AlertCategory = z.infer<typeof AlertCategorySchema>;

export const AlertSeveritySchema = z.enum(['info', 'warning', 'critical']);
export type AlertSeverity = z.infer<typeof AlertSeveritySchema>;

export const IncomingAlertSchema = z.object({
  schema_version: z.string().default('1.0'),
  event_id: z.string().min(1),
  source: z.string().min(1),
  category: AlertCategorySchema,
  event_type: z.string().min(1),
  severity: AlertSeveritySchema,
  timestamp: z.string().datetime({ offset: true }).or(z.string().min(1)),
  device_id: z.string().min(1),
  message: z.string().min(1),
  metadata: z.record(z.unknown()).optional().default({}),
  resolve_key: z.string().min(1).optional(),
});

export type IncomingAlert = z.infer<typeof IncomingAlertSchema>;

export type IncidentStatus = 'active' | 'acknowledged' | 'resolved';

export interface IncidentRecord {
  id: string;
  group_key: string;
  source: string;
  device_id: string;
  category: AlertCategory;
  event_type: string;
  severity: AlertSeverity;
  status: IncidentStatus;
  occurrence_count: number;
  first_seen_at: string;
  last_seen_at: string;
  last_notified_at: string | null;
  resolved_at: string | null;
  acknowledged_at: string | null;
  acknowledged_by: string | null;
  latest_event_id: string;
  message: string;
  metadata: Record<string, unknown>;
}

export interface StoredAlertRecord {
  event_id: string;
  incident_id: string;
  source: string;
  category: AlertCategory;
  event_type: string;
  severity: AlertSeverity;
  timestamp: string;
  device_id: string;
  message: string;
  metadata: Record<string, unknown>;
  received_at: string;
  deduped: boolean;
}

export type DeliveryStatus = 'sent' | 'failed' | 'dlq';

export interface DeliveryLogRecord {
  id: string;
  incident_id: string;
  event_id: string;
  channel: string;
  adapter: string;
  status: DeliveryStatus;
  attempts: number;
  last_error: string | null;
  created_at: string;
  updated_at: string;
}
