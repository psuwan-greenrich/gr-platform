FROM node:22-alpine
WORKDIR /app
RUN chown node:node /app

USER node

# Install all dependencies (vite is needed at runtime for preview middleware)
COPY --chown=node:node package*.json ./
RUN npm ci

COPY --chown=node:node . .

# Vite inlines VITE_* variables at build time; runtime PG_* vars come from compose/env
ARG VITE_GOOGLE_MAPS_API_KEY=""
ENV VITE_GOOGLE_MAPS_API_KEY=${VITE_GOOGLE_MAPS_API_KEY}

RUN npm run build

ENV NODE_ENV=production

EXPOSE 5173

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD node -e "fetch('http://127.0.0.1:5173/').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"

CMD ["node", "node_modules/vite/bin/vite.js", "preview", "--host", "0.0.0.0", "--port", "5173", "--strictPort"]
