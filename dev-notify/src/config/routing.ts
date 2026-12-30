import { readFileSync, existsSync } from 'node:fs';
import { extname } from 'node:path';
import YAML from 'yaml';
import { z } from 'zod';
import type { IncomingAlert } from '../types/alert.js';

const ChannelTargetSchema = z.object({
  id: z.string().min(1),
  adapter: z.enum(['webhook', 'telegram', 'slack', 'discord', 'email', 'sms', 'whatsapp', 'push']),
  enabled: z.boolean().optional().default(true),
  config: z.record(z.unknown()).optional().default({}),
});

const RoutingRuleSchema = z.object({
  name: z.string().min(1),
  match: z
    .object({
      category: z.array(z.string()).optional(),
      event_type: z.array(z.string()).optional(),
      severity: z.array(z.string()).optional(),
    })
    .optional()
    .default({}),
  channels: z.array(z.string().min(1)).min(1),
  stop: z.boolean().optional().default(false),
});

const RoutingConfigSchema = z.object({
  channels: z.record(ChannelTargetSchema.omit({ id: true })).default({}),
  rules: z.array(RoutingRuleSchema).default([]),
});

export type ChannelTarget = z.infer<typeof ChannelTargetSchema>;
export type RoutingRule = z.infer<typeof RoutingRuleSchema>;

export interface RoutingConfig {
  channels: Record<string, ChannelTarget>;
  rules: RoutingRule[];
}

function interpolateEnv(value: unknown): unknown {
  if (typeof value === 'string') {
    return value.replace(/\$\{([A-Z0-9_]+)(?::-(.*?))?\}/g, (_m, name: string, fallback?: string) => {
      const envVal = process.env[name];
      if (envVal !== undefined && envVal !== '') return envVal;
      return fallback ?? '';
    });
  }
  if (Array.isArray(value)) {
    return value.map(interpolateEnv);
  }
  if (value && typeof value === 'object') {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value)) {
      out[k] = interpolateEnv(v);
    }
    return out;
  }
  return value;
}

export function loadRoutingConfig(filePath: string): RoutingConfig {
  if (!existsSync(filePath)) {
    return {
      channels: {
        default_webhook: {
          id: 'default_webhook',
          adapter: 'webhook',
          enabled: false,
          config: {},
        },
      },
      rules: [],
    };
  }

  const rawText = readFileSync(filePath, 'utf-8');
  const ext = extname(filePath).toLowerCase();
  const parsedRaw = ext === '.json' ? JSON.parse(rawText) : YAML.parse(rawText);
  const interpolated = interpolateEnv(parsedRaw);
  const parsed = RoutingConfigSchema.parse(interpolated);

  const channels: Record<string, ChannelTarget> = {};
  for (const [id, ch] of Object.entries(parsed.channels)) {
    channels[id] = { id, ...ch };
  }

  return { channels, rules: parsed.rules };
}

function matchPattern(pattern: string, value: string): boolean {
  if (pattern === '*') return true;
  if (pattern.endsWith('.*')) {
    const prefix = pattern.slice(0, -1);
    return value.startsWith(prefix);
  }
  return pattern === value;
}

export function resolveChannelsForAlert(alert: IncomingAlert, config: RoutingConfig): ChannelTarget[] {
  const matchedIds = new Set<string>();

  for (const rule of config.rules) {
    const { category, event_type, severity } = rule.match;
    if (category && category.length > 0 && !category.some((c) => matchPattern(c, alert.category))) {
      continue;
    }
    if (
      event_type &&
      event_type.length > 0 &&
      !event_type.some((e) => matchPattern(e, alert.event_type))
    ) {
      continue;
    }
    if (severity && severity.length > 0 && !severity.some((s) => matchPattern(s, alert.severity))) {
      continue;
    }

    for (const chId of rule.channels) {
      const ch = config.channels[chId];
      if (ch && ch.enabled) {
        matchedIds.add(chId);
      }
    }

    if (rule.stop) break;
  }

  return Array.from(matchedIds)
    .map((id) => config.channels[id])
    .filter((c): c is ChannelTarget => Boolean(c));
}
