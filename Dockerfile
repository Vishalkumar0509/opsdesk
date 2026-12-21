FROM node:22.16.0-alpine AS frontend-build

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13.18-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    nginx supervisor \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system opsdesk \
    && useradd --system --gid opsdesk --no-create-home opsdesk

WORKDIR /app

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=frontend-build /frontend/dist/ /usr/share/nginx/html/

COPY deployment/nginx.conf.template /etc/nginx/opsdesk.conf.template
COPY deployment/supervisord.conf /etc/supervisor/conf.d/opsdesk.conf
COPY deployment/start.sh /usr/local/bin/start-opsdesk

RUN chmod +x /usr/local/bin/start-opsdesk \
    && mkdir -p /app/staticfiles \
    && chown -R opsdesk:opsdesk /app \
    && rm -f /etc/nginx/sites-enabled/default

EXPOSE 10000

CMD ["/usr/local/bin/start-opsdesk"]
