import { buildApp } from './app.js';
import { loadEnv } from './config/env.js';

async function main() {
  const env = loadEnv();
  const ctx = await buildApp({ env });

  await ctx.app.listen({ port: env.PORT, host: env.HOST });
  ctx.logger.info(
    {
      port: env.PORT,
      host: env.HOST,
      dbDriver: env.DB_DRIVER,
      queueMode: env.QUEUE_MODE,
      mqttEnabled: env.MQTT_ENABLED,
    },
    'dev-notify server started'
  );

  const shutdown = async (signal: string) => {
    ctx.logger.info({ signal }, 'Shutting down dev-notify');
    await ctx.app.close();
    if (ctx.mqttConsumer) await ctx.mqttConsumer.stop();
    await ctx.queue.stop();
    await ctx.store.close();
    process.exit(0);
  };

  process.on('SIGINT', () => void shutdown('SIGINT'));
  process.on('SIGTERM', () => void shutdown('SIGTERM'));
}

main().catch((err) => {
  console.error('Fatal startup error:', err);
  process.exit(1);
});
