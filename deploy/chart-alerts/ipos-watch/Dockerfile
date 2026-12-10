# ipos-watch: PRICE, LINES, LINEEVAL, RULES, EVENTS, DIGEST, OPS. Build context = repo root.
# Same base image digest as tickview/Dockerfile. DIGEST sends through ipos/alerts/sender.py (R1 F13: a thin Bot API call, same
# request as ipos/export/telegram.py), so the image needs only ipos/alerts, ipos/aggregate/regime and ipos/indicators
# (no duckdb, pydantic or jsonschema; no data, no holdings files).
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TICKVIEW_DATA_DIR=/tickview-data

RUN useradd --create-home --uid 10002 ipos \
 && mkdir -p /app/ipos /app/configs /tickview-data /app-data/alert-digests \
 && chown -R ipos:ipos /app /app-data

WORKDIR /app

COPY deploy/chart-alerts/ipos-watch/requirements-runtime.txt /app/requirements-runtime.txt
RUN pip install -r requirements-runtime.txt

COPY --chown=ipos:ipos ipos/__init__.py /app/ipos/__init__.py
COPY --chown=ipos:ipos ipos/alerts/ /app/ipos/alerts/
COPY --chown=ipos:ipos ipos/indicators/ /app/ipos/indicators/
COPY --chown=ipos:ipos ipos/aggregate/ /app/ipos/aggregate/
# Baked copy = fallback only; compose mounts configs/alert_universe.yaml read-only at /config/alert_universe.yaml (ALERT_UNIVERSE_PATH).
COPY --chown=ipos:ipos configs/alert_universe.yaml /app/configs/alert_universe.yaml
# TRACK (indicator-and-macro-tracking.md E22): the registry and the indicator universe, same pattern: baked fallback, compose mounts the repo files.
COPY --chown=ipos:ipos configs/registry.yaml /app/configs/registry.yaml
COPY --chown=ipos:ipos configs/indicator_universe.yaml /app/configs/indicator_universe.yaml

# B9: the build tag (date-time) is the BUILD_REF written to every runs row and to the SCHEDULE start-up log line.
ARG IPOS_TAG=dev
ENV BUILD_REF=$IPOS_TAG

USER ipos
CMD ["python", "-m", "ipos.alerts.cli", "run-once"]
