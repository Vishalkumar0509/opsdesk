#!/bin/sh
set -eu

PORT="${PORT:-10000}"

case "$PORT" in
    ''|*[!0-9]*)
        echo "Invalid PORT value: $PORT" >&2
        exit 1
        ;;
esac

sed "s/__PORT__/${PORT}/g" \
    /etc/nginx/opsdesk.conf.template \
    > /etc/nginx/sites-enabled/default

nginx -t

echo "Waiting for PostgreSQL and applying migrations..."

attempt=1
until python manage.py migrate --noinput; do
    if [ "$attempt" -ge 12 ]; then
        echo "Database migration failed after 12 attempts." >&2
        exit 1
    fi
    attempt=$((attempt + 1))
    echo "Database not ready; retrying in 5 seconds..."
    sleep 5
done

python manage.py collectstatic --noinput

exec /usr/bin/supervisord -n -c /etc/supervisor/supervisord.conf
