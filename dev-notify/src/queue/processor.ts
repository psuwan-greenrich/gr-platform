import type { NotificationDispatcher } from '../channels/dispatcher.js';
import { resolveChannelsForAlert, type RoutingConfig } from '../config/routing.js';
import type { AlertStore } from '../db/store.js';
import type { IncidentRecord, IncomingAlert } from '../types/alert.js';
import type { AppLogger } from '../utils/logger.js';

export interface ProcessorOptions {
  cooldownWindowSec: number;
  sendRecoveryNotifications: boolean;
}

export interface ProcessResult {
  outcome: 'deduplicated' | 'notified' | 'suppressed' | 'resolved';
  incidentId?: string;
}

export function buildGroupKey(source: string, deviceId: string, eventType: string): string {
  return `${source}:${deviceId}:${eventType}`;
}

export class AlertProcessor {
  constructor(
    private readonly store: AlertStore,
    private readonly routingConfig: RoutingConfig,
    private readonly dispatcher: NotificationDispatcher,
    private readonly options: ProcessorOptions,
    private readonly logger: AppLogger
  ) {}

  async process(alert: IncomingAlert): Promise<ProcessResult> {
    if (await this.store.hasEventId(alert.event_id)) {
      this.logger.info({ event_id: alert.event_id }, 'Duplicate event_id ignored');
      return { outcome: 'deduplicated' };
    }

    const isRecovery = alert.event_type.endsWith('.recovered') || Boolean(alert.resolve_key);
    if (isRecovery) {
      return this.handleRecovery(alert);
    }

    const groupKey = buildGroupKey(alert.source, alert.device_id, alert.event_type);
    const nowIso = new Date().toISOString();
    const existing = await this.store.findOpenIncident(groupKey);

    let incident: IncidentRecord;
    let shouldNotify = true;

    if (!existing) {
      incident = await this.store.createIncident({
        group_key: groupKey,
        alert,
        last_notified_at: nowIso,
      });
    } else {
      const lastNotifiedMs = existing.last_notified_at
        ? new Date(existing.last_notified_at).getTime()
        : 0;
      const elapsedSec = (Date.now() - lastNotifiedMs) / 1000;
      shouldNotify = elapsedSec >= this.options.cooldownWindowSec;

      incident = await this.store.updateIncidentOccurrence({
        id: existing.id,
        alert,
        last_notified_at: shouldNotify ? nowIso : undefined,
      });
    }

    await this.store.recordAlert(alert, incident.id, !shouldNotify);

    if (!shouldNotify) {
      this.logger.info(
        {
          event_id: alert.event_id,
          incident_id: incident.id,
          group_key: groupKey,
          occurrence_count: incident.occurrence_count,
        },
        'Alert suppressed within cooldown window'
      );
      return { outcome: 'suppressed', incidentId: incident.id };
    }

    const targets = resolveChannelsForAlert(alert, this.routingConfig);
    if (targets.length > 0) {
      await this.dispatcher.dispatch(targets, { kind: 'alert', incident, alert });
    } else {
      this.logger.debug(
        { event_id: alert.event_id, incident_id: incident.id },
        'No enabled channels matched alert'
      );
    }

    return { outcome: 'notified', incidentId: incident.id };
  }

  private async handleRecovery(alert: IncomingAlert): Promise<ProcessResult> {
    const candidate = await this.findIncidentToResolve(alert);
    const nowIso = new Date().toISOString();

    if (!candidate) {
      // No open incident found; still record the alert against a new resolved incident for auditability
      const groupKey = buildGroupKey(alert.source, alert.device_id, alert.event_type);
      const created = await this.store.createIncident({
        group_key: groupKey,
        alert,
        last_notified_at: null,
      });
      const resolved = (await this.store.resolveIncident(created.id, nowIso, alert.event_id))!;
      await this.store.recordAlert(alert, resolved.id, false);
      return { outcome: 'resolved', incidentId: resolved.id };
    }

    const resolved = (await this.store.resolveIncident(candidate.id, nowIso, alert.event_id))!;
    await this.store.recordAlert(alert, resolved.id, false);

    if (this.options.sendRecoveryNotifications) {
      const targets = resolveChannelsForAlert(alert, this.routingConfig);
      if (targets.length > 0) {
        await this.dispatcher.dispatch(targets, {
          kind: 'recovery',
          incident: resolved,
          alert,
        });
      }
    }

    this.logger.info(
      { event_id: alert.event_id, incident_id: resolved.id },
      'Incident correlated and resolved'
    );
    return { outcome: 'resolved', incidentId: resolved.id };
  }

  private async findIncidentToResolve(alert: IncomingAlert): Promise<IncidentRecord | null> {
    if (alert.resolve_key) {
      const directKey = alert.resolve_key.includes(':')
        ? alert.resolve_key
        : buildGroupKey(alert.source, alert.device_id, alert.resolve_key);
      const found = await this.store.findOpenIncident(directKey);
      if (found) return found;
    }

    const openIncidents = await this.store.listIncidents({ status: 'active', limit: 100 });
    const ackedIncidents = await this.store.listIncidents({ status: 'acknowledged', limit: 100 });
    const pool = [...openIncidents, ...ackedIncidents];

    const prefix = alert.event_type.replace(/\.recovered$/, '.');
    return (
      pool.find(
        (inc) =>
          inc.source === alert.source &&
          inc.device_id === alert.device_id &&
          (inc.event_type.startsWith(prefix) || inc.category === alert.category)
      ) ?? null
    );
  }
}
