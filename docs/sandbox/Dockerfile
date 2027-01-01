# Minimal image for offline Python projects. Build once on a networked machine.
FROM python:3.12-slim
RUN python -m pip install --no-cache-dir pytest==8.4.2 coverage==7.6.12 build==1.3.0 setuptools==80.9.0 wheel==0.45.1
USER 65534:65534
