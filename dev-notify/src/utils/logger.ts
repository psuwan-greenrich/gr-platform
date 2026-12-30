import pino from 'pino';

export function createLogger(level = process.env.LOG_LEVEL || 'info') {
  return pino({
    level,
    redact: {
      paths: [
        'req.headers["x-api-key"]',
        'req.headers["x-signature-256"]',
        'req.headers.authorization',
        '*.password',
        '*.pass',
        '*.token',
        '*.botToken',
        '*.secret',
        '*.apiKey',
        '*.webhookUrl',
      ],
      censor: '[REDACTED]',
    },
    formatters: {
      level(label) {
        return { level: label };
      },
    },
    timestamp: pino.stdTimeFunctions.isoTime,
  });
}

export type AppLogger = ReturnType<typeof createLogger>;
