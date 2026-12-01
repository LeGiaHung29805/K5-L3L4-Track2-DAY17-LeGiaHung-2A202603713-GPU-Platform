# Build targets are design artifacts; Linux image builds are not yet measured.
FROM python:3.12-slim AS gateway
WORKDIR /app
COPY submission/s3/app /app/submission/s3/app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
USER 10001
EXPOSE 8080
ENTRYPOINT ["python", "-m", "submission.s3.app.server"]

FROM gateway AS worker
USER root
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && apt-get clean
COPY requirements.txt requirements-gpu.txt /app/
RUN python -m pip install --no-cache-dir -r requirements-gpu.txt
COPY lab /app/lab
COPY results/s1/ckpt_train_batch32.pt /opt/model/model.pt
USER 10001
