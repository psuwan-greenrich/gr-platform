import type { FastifyInstance } from 'fastify';
import { z } from 'zod';
import type { AlertStore } from '../db/store.js';
import type { IngestQueue } from '../queue/ingestQueue.js';
import {
  AlertCategorySchema,
  AlertSeveritySchema,
  IncomingAlertSchema,
} from '../types/alert.js';
import type { AppEnv } from '../config/env.js';
import type { RoutingConfig } from '../config/routing.js';
import { getDashboardHtml } from '../ui/dashboardHtml.js';
import { createAuthHook } from './auth.js';

const ListQuerySchema = z.object({
  status: z.enum(['active', 'acknowledged', 'resolved']).optional(),
  category: AlertCategorySchema.optional(),
  severity: AlertSeveritySchema.optional(),
  limit: z.coerce.number().int().min(1).max(200).optional(),
  offset: z.coerce.number().int().min(0).optional(),
});

const AckBodySchema = z
  .object({
    acknowledged_by: z.string().min(1).optional(),
  })
  .optional();

export function registerRoutes(
  app: FastifyInstance,
  deps: { env: AppEnv; store: AlertStore; queue: IngestQueue; routingConfig: RoutingConfig }
): void {
  const { env, store, queue, routingConfig } = deps;
  const verifyAuth = createAuthHook(env);

  app.get('/', async (_req, reply) => {
    return reply.type('text/html; charset=utf-8').send(getDashboardHtml());
  });

  app.get('/healthz', async (_req, reply) => {
    const [dbOk, queueOk] = await Promise.all([
      store.ping().catch(() => false),
      queue.isReady().catch(() => false),
    ]);
    const ok = dbOk && queueOk;
    return reply.code(ok ? 200 : 503).send({
      ok,
      db: dbOk,
      queue: queueOk,
      pending: queue.pendingCount(),
      timestamp: new Date().toISOString(),
    });
  });

  app.post('/api/v1/alerts', { preHandler: verifyAuth }, async (req, reply) => {
    const parsed = IncomingAlertSchema.safeParse(req.body);
    if (!parsed.success) {
      return reply.code(400).send({
        error: 'ValidationError',
        details: parsed.error.flatten(),
      });
    }

    await queue.enqueue(parsed.data);
    return reply.code(202).send({
      accepted: true,
      event_id: parsed.data.event_id,
    });
  });

  app.get('/api/v1/alerts', { preHandler: verifyAuth }, async (req, reply) => {
    const parsed = ListQuerySchema.safeParse(req.query);
    if (!parsed.success) {
      return reply.code(400).send({
        error: 'ValidationError',
        details: parsed.error.flatten(),
      });
    }

    const items = await store.listIncidents(parsed.data);
    return reply.send({ count: items.length, items });
  });

  app.get('/api/v1/alerts/:id', { preHandler: verifyAuth }, async (req, reply) => {
    const { id } = req.params as { id: string };
    const detail = await store.getIncidentDetail(id);
    if (!detail) {
      return reply.code(404).send({ error: 'NotFound', message: `Incident "${id}" not found` });
    }
    return reply.send(detail);
  });

  app.post('/api/v1/alerts/:id/ack', { preHandler: verifyAuth }, async (req, reply) => {
    const { id } = req.params as { id: string };
    const body = AckBodySchema.safeParse(req.body);
    const acknowledgedBy = body.success ? body.data?.acknowledged_by : undefined;

    const updated = await store.acknowledgeIncident(id, acknowledgedBy);
    if (!updated) {
      return reply.code(404).send({ error: 'NotFound', message: `Incident "${id}" not found` });
    }
    return reply.send({ incident: updated });
  });

  app.get('/api/v1/dlq', { preHandler: verifyAuth }, async (_req, reply) => {
    const items = await store.listDlq(100);
    return reply.send({ count: items.length, items });
  });

  app.get('/api/v1/channels', { preHandler: verifyAuth }, async (_req, reply) => {
    const channels = Object.values(routingConfig.channels).map((ch) => ({
      id: ch.id,
      adapter: ch.adapter,
      enabled: ch.enabled,
    }));
    return reply.send({
      channels,
      rules: routingConfig.rules,
    });
  });
}
