FROM node:24-slim
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY apps/web/package*.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY apps/web/ ./
# URL de loopback usada só pelo navegador na máquina que executa a demonstração.
ENV NEXT_PUBLIC_API_URL=http://127.0.0.1:18081
RUN npm run build
CMD ["npm", "run", "start", "--", "--hostname", "0.0.0.0"]
