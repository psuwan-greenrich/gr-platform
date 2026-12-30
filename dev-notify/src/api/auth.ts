import { createHmac, timingSafeEqual } from 'node:crypto';
import type { FastifyReply, FastifyRequest } from 'fastify';
import type { AppEnv } from '../config/env.js';

declare module 'fastify' {
  interface FastifyRequest {
    rawBody?: Buffer;
  }
}

function safeEqual(a: string, b: string): boolean {
  const bufA = Buffer.from(a);
  const bufB = Buffer.from(b);
  if (bufA.length !== bufB.length) return false;
  return timingSafeEqual(bufA, bufB);
}

export function createAuthHook(env: AppEnv) {
  return async function verifyAuth(req: FastifyRequest, reply: FastifyReply): Promise<void> {
    const apiKeyConfigured = Boolean(env.NOTIFY_API_KEY);
    const hmacConfigured = Boolean(env.NOTIFY_HMAC_SECRET);

    if (!apiKeyConfigured && !hmacConfigured) {
      return;
    }

    const providedKey = req.headers['x-api-key'];
    if (apiKeyConfigured && typeof providedKey === 'string' && safeEqual(providedKey, env.NOTIFY_API_KEY)) {
      return;
    }

    const providedSig = req.headers['x-signature-256'];
    if (hmacConfigured && typeof providedSig === 'string') {
      const raw = req.rawBody ?? Buffer.from(JSON.stringify(req.body ?? {}));
      const expectedHex = createHmac('sha256', env.NOTIFY_HMAC_SECRET).update(raw).digest('hex');
      const expectedPrefixed = `sha256=${expectedHex}`;
      if (safeEqual(providedSig, expectedPrefixed) || safeEqual(providedSig, expectedHex)) {
        return;
      }
    }

    await reply.code(401).send({
      error: 'Unauthorized',
      message: 'Valid X-API-Key or X-Signature-256 header required',
    });
  };
}
