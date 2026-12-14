FROM node:22-bookworm-slim AS cli
RUN npm install --global --no-fund --no-audit @openai/codex@0.177.4 \
    && cp "$(find /usr/local/lib/node_modules/@openai -type f -name codex -print -quit)" /tmp/codex \
    && /tmp/codex --version

FROM python:3.12-slim-bookworm
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
RUN pip install --no-cache-dir numpy==2.2.6 scipy==1.15.3 soundfile==0.13.1 \
    pillow==11.3.0 matplotlib==3.10.3 opencv-python-headless==4.11.0.86
COPY --from=cli /tmp/codex /usr/local/bin/codex
WORKDIR /app
COPY map.png clip.wav ./
