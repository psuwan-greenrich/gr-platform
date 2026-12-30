import { Redis } from 'ioredis';
import mqtt, { type MqttClient } from 'mqtt';
import { IncomingAlertSchema, type IncomingAlert } from '../types/alert.js';
import type { AppLogger } from '../utils/logger.js';
import type { AlertProcessor } from './processor.js';

export interface IngestQueue {
  enqueue(alert: IncomingAlert): Promise<void>;
  isReady(): Promise<boolean>;
  start(): Promise<void>;
  stop(): Promise<void>;
  pendingCount(): number;
}

export class MemoryIngestQueue implements IngestQueue {
  private readonly items: IncomingAlert[] = [];
  private processing = false;
  private stopped = false;
  private idleResolvers: Array<() => void> = [];

  constructor(
    private readonly processor: AlertProcessor,
    private readonly logger: AppLogger
  ) {}

  async start(): Promise<void> {
    this.stopped = false;
  }

  async stop(): Promise<void> {
    this.stopped = true;
    await this.drain();
  }

  async isReady(): Promise<boolean> {
    return !this.stopped;
  }

  pendingCount(): number {
    return this.items.length + (this.processing ? 1 : 0);
  }

  async enqueue(alert: IncomingAlert): Promise<void> {
    this.items.push(alert);
    if (!this.processing) {
      queueMicrotask(() => {
        void this.pump();
      });
    }
  }

  async drain(): Promise<void> {
    if (!this.processing && this.items.length === 0) return;
    await new Promise<void>((resolve) => {
      this.idleResolvers.push(resolve);
    });
  }

  private async pump(): Promise<void> {
    if (this.processing) return;
    this.processing = true;

    try {
      while (this.items.length > 0) {
        const next = this.items.shift()!;
        try {
          await this.processor.process(next);
        } catch (err) {
          this.logger.error({ err, event_id: next.event_id }, 'Failed processing alert from memory queue');
        }
      }
    } finally {
      this.processing = false;
      const resolvers = this.idleResolvers.splice(0);
      for (const r of resolvers) r();
    }
  }
}

export class RedisIngestQueue implements IngestQueue {
  private readonly producer: Redis;
  private readonly consumer: Redis;
  private stopped = false;
  private loopPromise: Promise<void> | null = null;

  constructor(
    private readonly redisUrl: string,
    private readonly queueKey: string,
    private readonly processor: AlertProcessor,
    private readonly logger: AppLogger
  ) {
    this.producer = new Redis(redisUrl, { lazyConnect: true, maxRetriesPerRequest: 2 });
    this.consumer = new Redis(redisUrl, { lazyConnect: true, maxRetriesPerRequest: null });
  }

  async start(): Promise<void> {
    await this.producer.connect();
    await this.consumer.connect();
    this.stopped = false;
    this.loopPromise = this.consumeLoop();
  }

  async stop(): Promise<void> {
    this.stopped = true;
    this.consumer.disconnect();
    this.producer.disconnect();
    if (this.loopPromise) {
      await this.loopPromise.catch(() => undefined);
    }
  }

  async isReady(): Promise<boolean> {
    try {
      const res = await this.producer.ping();
      return res === 'PONG';
    } catch {
      return false;
    }
  }

  pendingCount(): number {
    return 0;
  }

  async enqueue(alert: IncomingAlert): Promise<void> {
    await this.producer.rpush(this.queueKey, JSON.stringify(alert));
  }

  private async consumeLoop(): Promise<void> {
    while (!this.stopped) {
      try {
        const result = await this.consumer.blpop(this.queueKey, 2);
        if (!result) continue;
        const [, raw] = result;
        const parsed = IncomingAlertSchema.parse(JSON.parse(raw));
        await this.processor.process(parsed);
      } catch (err) {
        if (!this.stopped) {
          this.logger.error({ err }, 'Redis queue consumer error');
          await new Promise((r) => setTimeout(r, 1000));
        }
      }
    }
  }
}

export class MqttAlertConsumer {
  private client: MqttClient | null = null;

  constructor(
    private readonly brokerUrl: string,
    private readonly topic: string,
    private readonly username: string,
    private readonly password: string,
    private readonly queue: IngestQueue,
    private readonly logger: AppLogger
  ) {}

  start(): void {
    this.client = mqtt.connect(this.brokerUrl, {
      username: this.username || undefined,
      password: this.password || undefined,
      reconnectPeriod: 5000,
    });

    this.client.on('connect', () => {
      this.logger.info({ brokerUrl: this.brokerUrl, topic: this.topic }, 'MQTT alert consumer connected');
      this.client?.subscribe(this.topic, (err) => {
        if (err) this.logger.error({ err }, 'MQTT subscribe failed');
      });
    });

    this.client.on('message', (_topic, payload) => {
      try {
        const parsed = IncomingAlertSchema.parse(JSON.parse(payload.toString('utf-8')));
        void this.queue.enqueue(parsed);
      } catch (err) {
        this.logger.warn({ err }, 'Invalid MQTT alert payload ignored');
      }
    });

    this.client.on('error', (err) => {
      this.logger.error({ err }, 'MQTT consumer error');
    });
  }

  async stop(): Promise<void> {
    if (!this.client) return;
    await new Promise<void>((resolve) => {
      this.client?.end(false, {}, () => resolve());
    });
    this.client = null;
  }
}
