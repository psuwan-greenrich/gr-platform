import { createHmac } from 'node:crypto';
import nodemailer from 'nodemailer';
import type { AppEnv } from '../config/env.js';
import type { ChannelTarget } from '../config/routing.js';
import type { ChannelAdapter, NotificationPayload } from './types.js';

function formatTextMessage(payload: NotificationPayload): string {
  const { kind, incident, alert } = payload;
  const tag = kind === 'recovery' ? 'RESOLVED' : alert.severity.toUpperCase();
  return [
    `[${tag}] ${alert.category.toUpperCase()} :: ${alert.event_type}`,
    `Source: ${alert.source} | Device: ${alert.device_id}`,
    `Message: ${alert.message}`,
    `Incident: ${incident.id} (occurrences: ${incident.occurrence_count})`,
    `Time: ${alert.timestamp}`,
  ].join('\n');
}

async function postJson(
  url: string,
  body: unknown,
  headers: Record<string, string> = {},
  timeoutMs = 5000
): Promise<void> {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...headers },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(timeoutMs),
  });

  if (!res.ok) {
    const text = await res.text().catch(() => '');
    throw new Error(`HTTP ${res.status}: ${text.slice(0, 200)}`);
  }
}

export class WebhookAdapter implements ChannelAdapter {
  readonly name = 'webhook';

  constructor(private readonly env: AppEnv) {}

  async send(target: ChannelTarget, payload: NotificationPayload): Promise<void> {
    const url = String(target.config.url || '');
    if (!url) throw new Error(`Webhook channel "${target.id}" missing url`);

    const bodyObj = {
      kind: payload.kind,
      incident_id: payload.incident.id,
      status: payload.incident.status,
      occurrence_count: payload.incident.occurrence_count,
      alert: payload.alert,
      sent_at: new Date().toISOString(),
    };
    const rawBody = JSON.stringify(bodyObj);
    const secret = String(target.config.secret || this.env.WEBHOOK_SIGNING_SECRET || '');
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (secret) {
      const sig = createHmac('sha256', secret).update(rawBody).digest('hex');
      headers['X-Notify-Signature'] = `sha256=${sig}`;
    }

    const timeoutMs = Number(target.config.timeout_ms || 5000);
    const res = await fetch(url, {
      method: 'POST',
      headers,
      body: rawBody,
      signal: AbortSignal.timeout(timeoutMs),
    });

    if (!res.ok) {
      const text = await res.text().catch(() => '');
      throw new Error(`Webhook HTTP ${res.status}: ${text.slice(0, 200)}`);
    }
  }
}

export class TelegramAdapter implements ChannelAdapter {
  readonly name = 'telegram';

  constructor(private readonly env: AppEnv) {}

  async send(target: ChannelTarget, payload: NotificationPayload): Promise<void> {
    const botToken = String(target.config.bot_token || this.env.TELEGRAM_BOT_TOKEN || '');
    const chatId = String(target.config.chat_id || this.env.TELEGRAM_CHAT_ID || '');
    if (!botToken || !chatId) {
      throw new Error(`Telegram channel "${target.id}" missing bot_token or chat_id`);
    }

    const url = `https://api.telegram.org/bot${botToken}/sendMessage`;
    await postJson(url, {
      chat_id: chatId,
      text: formatTextMessage(payload),
    });
  }
}

export class SlackAdapter implements ChannelAdapter {
  readonly name = 'slack';

  constructor(private readonly env: AppEnv) {}

  async send(target: ChannelTarget, payload: NotificationPayload): Promise<void> {
    const webhookUrl = String(target.config.webhook_url || this.env.SLACK_WEBHOOK_URL || '');
    if (!webhookUrl) {
      throw new Error(`Slack channel "${target.id}" missing webhook_url`);
    }

    await postJson(webhookUrl, { text: formatTextMessage(payload) });
  }
}

export class DiscordAdapter implements ChannelAdapter {
  readonly name = 'discord';

  constructor(private readonly env: AppEnv) {}

  async send(target: ChannelTarget, payload: NotificationPayload): Promise<void> {
    const webhookUrl = String(target.config.webhook_url || this.env.DISCORD_WEBHOOK_URL || '');
    if (!webhookUrl) {
      throw new Error(`Discord channel "${target.id}" missing webhook_url`);
    }

    await postJson(webhookUrl, { content: formatTextMessage(payload) });
  }
}

export class EmailAdapter implements ChannelAdapter {
  readonly name = 'email';

  constructor(private readonly env: AppEnv) {}

  async send(target: ChannelTarget, payload: NotificationPayload): Promise<void> {
    const host = String(target.config.smtp_host || this.env.SMTP_HOST || '');
    const to = String(target.config.to || '');
    const from = String(target.config.from || this.env.SMTP_FROM || this.env.SMTP_USER || '');
    if (!host || !to) {
      throw new Error(`Email channel "${target.id}" missing SMTP_HOST or recipient "to"`);
    }

    const smtpSecureRaw = target.config.smtp_secure ?? this.env.SMTP_SECURE;
    const secure = smtpSecureRaw === true || smtpSecureRaw === 'true';

    const transporter = nodemailer.createTransport({
      host,
      port: Number(target.config.smtp_port || this.env.SMTP_PORT),
      secure,
      auth:
        this.env.SMTP_USER && this.env.SMTP_PASS
          ? { user: this.env.SMTP_USER, pass: this.env.SMTP_PASS }
          : undefined,
    });

    const prefix = payload.kind === 'recovery' ? '[RESOLVED]' : `[${payload.alert.severity.toUpperCase()}]`;
    await transporter.sendMail({
      from,
      to,
      subject: `${prefix} ${payload.alert.category} - ${payload.alert.event_type} (${payload.alert.device_id})`,
      text: formatTextMessage(payload),
    });
  }
}

export class PluggableGatewayAdapter implements ChannelAdapter {
  constructor(readonly name: 'sms' | 'whatsapp' | 'push') {}

  async send(target: ChannelTarget, payload: NotificationPayload): Promise<void> {
    const gatewayUrl = String(target.config.gateway_url || '');
    const recipient = String(target.config.to || '');
    if (!gatewayUrl) {
      throw new Error(`${this.name.toUpperCase()} channel "${target.id}" missing gateway_url`);
    }

    await postJson(gatewayUrl, {
      channel: this.name,
      to: recipient,
      message: formatTextMessage(payload),
      incident_id: payload.incident.id,
      event_id: payload.alert.event_id,
      severity: payload.alert.severity,
    });
  }
}

export function createAdapterRegistry(env: AppEnv): Record<string, ChannelAdapter> {
  return {
    webhook: new WebhookAdapter(env),
    telegram: new TelegramAdapter(env),
    slack: new SlackAdapter(env),
    discord: new DiscordAdapter(env),
    email: new EmailAdapter(env),
    sms: new PluggableGatewayAdapter('sms'),
    whatsapp: new PluggableGatewayAdapter('whatsapp'),
    push: new PluggableGatewayAdapter('push'),
  };
}
