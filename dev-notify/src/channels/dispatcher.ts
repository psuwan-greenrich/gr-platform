import type { ChannelTarget } from '../config/routing.js';
import type { AlertStore } from '../db/store.js';
import type { AppLogger } from '../utils/logger.js';
import type { ChannelAdapter, NotificationPayload } from './types.js';

export interface RetryPolicy {
  maxAttempts: number;
  baseDelayMs: number;
  maxDelayMs: number;
}

function computeBackoffWithJitter(attempt: number, policy: RetryPolicy): number {
  const exp = Math.min(policy.maxDelayMs, policy.baseDelayMs * Math.pow(2, attempt - 1));
  const jitter = Math.floor(Math.random() * Math.max(1, Math.floor(exp * 0.25)));
  return exp + jitter;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export class NotificationDispatcher {
  constructor(
    private readonly adapters: Record<string, ChannelAdapter>,
    private readonly store: AlertStore,
    private readonly retryPolicy: RetryPolicy,
    private readonly logger: AppLogger
  ) {}

  async dispatch(targets: ChannelTarget[], payload: NotificationPayload): Promise<void> {
    await Promise.all(targets.map((target) => this.deliverToTarget(target, payload)));
  }

  private async deliverToTarget(target: ChannelTarget, payload: NotificationPayload): Promise<void> {
    const adapter = this.adapters[target.adapter];
    if (!adapter) {
      const errMsg = `No adapter registered for "${target.adapter}"`;
      await this.store.recordDelivery({
        incident_id: payload.incident.id,
        event_id: payload.alert.event_id,
        channel: target.id,
        adapter: target.adapter,
        status: 'dlq',
        attempts: 0,
        last_error: errMsg,
      });
      await this.store.recordDlq({
        incident_id: payload.incident.id,
        event_id: payload.alert.event_id,
        channel: target.id,
        adapter: target.adapter,
        payload: payload as unknown as Record<string, unknown>,
        error: errMsg,
        attempts: 0,
      });
      return;
    }

    let lastError = '';
    for (let attempt = 1; attempt <= this.retryPolicy.maxAttempts; attempt++) {
      try {
        await adapter.send(target, payload);
        await this.store.recordDelivery({
          incident_id: payload.incident.id,
          event_id: payload.alert.event_id,
          channel: target.id,
          adapter: target.adapter,
          status: 'sent',
          attempts: attempt,
        });
        this.logger.info(
          {
            incident_id: payload.incident.id,
            event_id: payload.alert.event_id,
            channel: target.id,
            adapter: target.adapter,
            attempt,
          },
          'Notification delivered'
        );
        return;
      } catch (err) {
        lastError = err instanceof Error ? err.message : String(err);
        this.logger.warn(
          {
            incident_id: payload.incident.id,
            event_id: payload.alert.event_id,
            channel: target.id,
            attempt,
            maxAttempts: this.retryPolicy.maxAttempts,
            err: lastError,
          },
          'Notification delivery attempt failed'
        );

        if (attempt < this.retryPolicy.maxAttempts) {
          await sleep(computeBackoffWithJitter(attempt, this.retryPolicy));
        }
      }
    }

    await this.store.recordDelivery({
      incident_id: payload.incident.id,
      event_id: payload.alert.event_id,
      channel: target.id,
      adapter: target.adapter,
      status: 'dlq',
      attempts: this.retryPolicy.maxAttempts,
      last_error: lastError,
    });

    await this.store.recordDlq({
      incident_id: payload.incident.id,
      event_id: payload.alert.event_id,
      channel: target.id,
      adapter: target.adapter,
      payload: payload as unknown as Record<string, unknown>,
      error: lastError,
      attempts: this.retryPolicy.maxAttempts,
    });

    this.logger.error(
      {
        incident_id: payload.incident.id,
        event_id: payload.alert.event_id,
        channel: target.id,
        attempts: this.retryPolicy.maxAttempts,
      },
      'Notification moved to DLQ after exhausting retries'
    );
  }
}
