import { describe, expect, it } from 'vitest';
import { NotificationDispatcher } from '../src/channels/dispatcher.js';
import type { ChannelAdapter, NotificationPayload } from '../src/channels/types.js';
import type { RoutingConfig } from '../src/config/routing.js';
import { SqliteAlertStore } from '../src/db/store.js';
import { AlertProcessor } from '../src/queue/processor.js';
import type { IncomingAlert } from '../src/types/alert.js';
import { createLogger } from '../src/utils/logger.js';

function makeAlert(overrides: Partial<IncomingAlert> = {}): IncomingAlert {
  return {
    schema_version: '1.0',
    event_id: 'evt-1',
    source: 'mediamtx-watchdog',
    category: 'camera',
    event_type: 'camera.lost',
    severity: 'warning',
    timestamp: new Date().toISOString(),
    device_id: 'CAM-02',
    message: 'Camera offline',
    metadata: {},
    ...overrides,
  };
}

function makeTestRouting(): RoutingConfig {
  return {
    channels: {
      test_wh: { id: 'test_wh', adapter: 'webhook', enabled: true, config: { url: 'http://test' } },
    },
    rules: [
      {
        name: 'all',
        match: {},
        channels: ['test_wh'],
        stop: false,
      },
    ],
  };
}

describe('AlertProcessor', () => {
  it('deduplicates repeated event_id deliveries', async () => {
    const store = new SqliteAlertStore(':memory:');
    await store.init();
    const sent: NotificationPayload[] = [];
    const adapter: ChannelAdapter = {
      name: 'webhook',
      async send(_t, payload) {
        sent.push(payload);
      },
    };
    const logger = createLogger('silent');
    const dispatcher = new NotificationDispatcher(
      { webhook: adapter },
      store,
      { maxAttempts: 2, baseDelayMs: 5, maxDelayMs: 20 },
      logger
    );
    const processor = new AlertProcessor(
      store,
      makeTestRouting(),
      dispatcher,
      { cooldownWindowSec: 60, sendRecoveryNotifications: true },
      logger
    );

    const first = await processor.process(makeAlert({ event_id: 'dup-1' }));
    const second = await processor.process(makeAlert({ event_id: 'dup-1' }));

    expect(first.outcome).toBe('notified');
    expect(second.outcome).toBe('deduplicated');
    expect(sent).toHaveLength(1);
    await store.close();
  });

  it('groups flapping alerts within cooldown window and suppresses duplicate notifications', async () => {
    const store = new SqliteAlertStore(':memory:');
    await store.init();
    const sent: NotificationPayload[] = [];
    const adapter: ChannelAdapter = {
      name: 'webhook',
      async send(_t, payload) {
        sent.push(payload);
      },
    };
    const logger = createLogger('silent');
    const dispatcher = new NotificationDispatcher(
      { webhook: adapter },
      store,
      { maxAttempts: 1, baseDelayMs: 5, maxDelayMs: 10 },
      logger
    );
    const processor = new AlertProcessor(
      store,
      makeTestRouting(),
      dispatcher,
      { cooldownWindowSec: 120, sendRecoveryNotifications: true },
      logger
    );

    const r1 = await processor.process(makeAlert({ event_id: 'flap-1' }));
    const r2 = await processor.process(makeAlert({ event_id: 'flap-2' }));
    const r3 = await processor.process(makeAlert({ event_id: 'flap-3' }));

    expect(r1.outcome).toBe('notified');
    expect(r2.outcome).toBe('suppressed');
    expect(r3.outcome).toBe('suppressed');
    expect(r2.incidentId).toBe(r1.incidentId);
    expect(sent).toHaveLength(1);

    const incident = await store.findIncidentById(r1.incidentId!);
    expect(incident?.occurrence_count).toBe(3);
    await store.close();
  });

  it('correlates *.recovered events to resolve open incidents and send recovery notice', async () => {
    const store = new SqliteAlertStore(':memory:');
    await store.init();
    const sent: NotificationPayload[] = [];
    const adapter: ChannelAdapter = {
      name: 'webhook',
      async send(_t, payload) {
        sent.push(payload);
      },
    };
    const logger = createLogger('silent');
    const dispatcher = new NotificationDispatcher(
      { webhook: adapter },
      store,
      { maxAttempts: 1, baseDelayMs: 5, maxDelayMs: 10 },
      logger
    );
    const processor = new AlertProcessor(
      store,
      makeTestRouting(),
      dispatcher,
      { cooldownWindowSec: 120, sendRecoveryNotifications: true },
      logger
    );

    const lost = await processor.process(makeAlert({ event_id: 'cam-lost-1', event_type: 'camera.lost' }));
    const rec = await processor.process(
      makeAlert({
        event_id: 'cam-rec-1',
        event_type: 'camera.recovered',
        severity: 'info',
        message: 'Camera back online',
      })
    );

    expect(rec.outcome).toBe('resolved');
    expect(rec.incidentId).toBe(lost.incidentId);

    const incident = await store.findIncidentById(lost.incidentId!);
    expect(incident?.status).toBe('resolved');
    expect(incident?.resolved_at).not.toBeNull();
    expect(sent.map((s) => s.kind)).toEqual(['alert', 'recovery']);
    await store.close();
  });
});
