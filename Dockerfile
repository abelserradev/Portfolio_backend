
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
# Único valor por defecto; Coolify/Compose sobreescriben con -e PORT / environment (evita 8000 vs 8010 en varios sitios)
ARG PORT=8010
ENV PORT=${PORT}

WORKDIR /app
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home /app --shell /usr/sbin/nologin app

COPY requirements.txt .
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -r requirements.txt \
    && pip uninstall -y pip \
    && rm -rf /usr/local/lib/python3.14/site-packages/pip \
        /usr/local/lib/python3.14/site-packages/pip-*.dist-info

COPY . .
RUN chown -R app:app /app

USER app

EXPOSE ${PORT}

# JSON form: the local hadolint gate fails on warning, and shell-form CMD is DL3025.
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD ["sh", "-c", "curl -sf --max-time 4 \"http://127.0.0.1:${PORT}/\" >/dev/null || exit 1"]

# FORWARDED_ALLOW_IPS: redes del reverse proxy (Coolify/Traefik), nunca * en prod
# sh -c keeps PORT and FORWARDED_ALLOW_IPS expandable; exec leaves uvicorn as PID 1.
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --host 0.0.0.0 --port \"${PORT}\" --proxy-headers --forwarded-allow-ips=\"${FORWARDED_ALLOW_IPS:-127.0.0.1}\""]
