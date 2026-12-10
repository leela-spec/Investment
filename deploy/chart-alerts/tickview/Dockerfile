# TickView (svopex/TickView) has no upstream Dockerfile; this one builds it headless.
# constraints.txt: uv pip compile requirements.txt --python-version 3.12 --no-header -o constraints.txt
# A TickView version change MUST update ARG TICKVIEW_COMMIT, the tag in compose.yaml and the schema in the spec (R-LINES-27).
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ARG TICKVIEW_COMMIT=8056c2f193ebdfdf64c2223ac44e1ebc7756013a

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TICKVIEW_DATA_DIR=/data

RUN useradd --create-home --uid 10001 tickview \
 && mkdir -p /app /data \
 && chown tickview:tickview /app /data

WORKDIR /app

ADD --chown=tickview:tickview https://codeload.github.com/svopex/TickView/tar.gz/${TICKVIEW_COMMIT} /tmp/tickview.tar.gz
RUN tar -xzf /tmp/tickview.tar.gz --strip-components=1 -C /app && rm /tmp/tickview.tar.gz

COPY constraints.txt /app/constraints.txt
RUN pip install -r requirements.txt -c constraints.txt \
 && chown -R tickview:tickview /app

USER tickview
VOLUME ["/data"]
EXPOSE 8095
CMD ["python","main.py","--port","8095"]
