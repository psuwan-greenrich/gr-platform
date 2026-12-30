import { config as loadDotenv } from 'dotenv';
import { z } from 'zod';

loadDotenv();

const EnvSchema = z.object({
  NODE_ENV: z.enum(['development', 'test', 'production']).default('development'),
  PORT: z.coerce.number().int().positive().default(4200),
  HOST: z.string().default('0.0.0.0'),
  LOG_LEVEL: z.enum(['fatal', 'error', 'warn', 'info', 'debug', 'trace', 'silent']).default('info'),

  NOTIFY_API_KEY: z.string().optional().default(''),
  NOTIFY_HMAC_SECRET: z.string().optional().default(''),

  DB_DRIVER: z.enum(['sqlite', 'postgres']).default('sqlite'),
  SQLITE_PATH: z.string().default('./data/notify.db'),
  DATABASE_URL: z.string().optional().default(''),

  ROUTING_CONFIG_PATH: z.string().default('./config/routing.example.yml'),

  COOLDOWN_WINDOW_SEC: z.coerce.number().int().nonnegative().default(120),
  SEND_RECOVERY_NOTIFICATIONS: z
    .string()
    .optional()
    .default('true')
    .transform((v) => v.toLowerCase() !== 'false'),

  RETRY_MAX_ATTEMPTS: z.coerce.number().int().positive().default(3),
  RETRY_BASE_DELAY_MS: z.coerce.number().int().positive().default(500),
  RETRY_MAX_DELAY_MS: z.coerce.number().int().positive().default(10000),

  QUEUE_MODE: z.enum(['memory', 'redis']).default('memory'),
  REDIS_URL: z.string().default('redis://localhost:6379'),
  REDIS_QUEUE_KEY: z.string().default('dev_notify:alerts'),

  MQTT_ENABLED: z
    .string()
    .optional()
    .default('false')
    .transform((v) => v.toLowerCase() === 'true'),
  MQTT_BROKER_URL: z.string().default('mqtt://localhost:1883'),
  MQTT_TOPIC: z.string().default('alerts/#'),
  MQTT_USERNAME: z.string().optional().default(''),
  MQTT_PASSWORD: z.string().optional().default(''),

  WEBHOOK_SIGNING_SECRET: z.string().optional().default(''),
  TELEGRAM_BOT_TOKEN: z.string().optional().default(''),
  TELEGRAM_CHAT_ID: z.string().optional().default(''),
  SLACK_WEBHOOK_URL: z.string().optional().default(''),
  DISCORD_WEBHOOK_URL: z.string().optional().default(''),

  SMTP_HOST: z.string().optional().default(''),
  SMTP_PORT: z.coerce.number().int().positive().default(587),
  SMTP_SECURE: z
    .string()
    .optional()
    .default('false')
    .transform((v) => v.toLowerCase() === 'true'),
  SMTP_USER: z.string().optional().default(''),
  SMTP_PASS: z.string().optional().default(''),
  SMTP_FROM: z.string().default('alerts@greenrich.local'),
});

export type AppEnv = z.infer<typeof EnvSchema>;

export function loadEnv(overrides: Record<string, string | undefined> = {}): AppEnv {
  return EnvSchema.parse({ ...process.env, ...overrides });
}
