import Fastify, { type FastifyInstance } from 'fastify';
import { registerRoutes } from './api/routes.js';
import { createAdapterRegistry } from './channels/adapters.js';
import { NotificationDispatcher } from './channels/dispatcher.js';
import type { ChannelAdapter } from './channels/types.js';
import type { AppEnv } from './config/env.js';
import { loadRoutingConfig, type RoutingConfig } from './config/routing.js';
import { PostgresAlertStore, SqliteAlertStore, type AlertStore } from './db/store.js';
import {
  MemoryIngestQueue,
  MqttAlertConsumer,
  RedisIngestQueue,
  type IngestQueue,
} from './queue/ingestQueue.js';
import { AlertProcessor } from './queue/processor.js';
import { createLogger, type AppLogger } from './utils/logger.js';

export interface BuildAppOptions {
  env: AppEnv;
  store?: AlertStore;
  routingConfig?: RoutingConfig;
  adapters?: Record<string, ChannelAdapter>;
  logger?: AppLogger;
}

export interface AppContext {
  app: FastifyInstance;
  store: AlertStore;
  queue: IngestQueue;
  processor: AlertProcessor;
  mqttConsumer: MqttAlertConsumer | null;
  logger: AppLogger;
}

export async function buildApp(options: BuildAppOptions): Promise<AppContext> {
  const { env } = options;
  const logger = options.logger ?? createLogger(env.LOG_LEVEL);

  const store: AlertStore =
    options.store ??
    (env.DB_DRIVER === 'postgres'
      ? new PostgresAlertStore(env.DATABASE_URL)
      : new SqliteAlertStore(env.SQLITE_PATH));

  await store.init();

  const routingConfig = options.routingConfig ?? loadRoutingConfig(env.ROUTING_CONFIG_PATH);
  const adapters = options.adapters ?? createAdapterRegistry(env);

  const dispatcher = new NotificationDispatcher(
    adapters,
    store,
    {
      maxAttempts: env.RETRY_MAX_ATTEMPTS,
      baseDelayMs: env.RETRY_BASE_DELAY_MS,
      maxDelayMs: env.RETRY_MAX_DELAY_MS,
    },
    logger
  );

  const processor = new AlertProcessor(
    store,
    routingConfig,
    dispatcher,
    {
      cooldownWindowSec: env.COOLDOWN_WINDOW_SEC,
      sendRecoveryNotifications: env.SEND_RECOVERY_NOTIFICATIONS,
    },
    logger
  );

  const queue: IngestQueue =
    env.QUEUE_MODE === 'redis'
      ? new RedisIngestQueue(env.REDIS_URL, env.REDIS_QUEUE_KEY, processor, logger)
      : new MemoryIngestQueue(processor, logger);

  await queue.start();

  let mqttConsumer: MqttAlertConsumer | null = null;
  if (env.MQTT_ENABLED) {
    mqttConsumer = new MqttAlertConsumer(
      env.MQTT_BROKER_URL,
      env.MQTT_TOPIC,
      env.MQTT_USERNAME,
      env.MQTT_PASSWORD,
      queue,
      logger
    );
    mqttConsumer.start();
  }

  const app = Fastify({ logger: false });

  // Preserve raw body buffer for HMAC-SHA256 signature verification
  app.addContentTypeParser('application/json', { parseAs: 'buffer' }, (req, body, done) => {
    const buf = Buffer.isBuffer(body) ? body : Buffer.from(body);
    req.rawBody = buf;
    if (buf.length === 0) {
      done(null, undefined);
      return;
    }
    try {
      done(null, JSON.parse(buf.toString('utf-8')));
    } catch (err) {
      done(err as Error, undefined);
    }
  });

  registerRoutes(app, { env, store, queue, routingConfig });

  return { app, store, queue, processor, mqttConsumer, logger };
}
