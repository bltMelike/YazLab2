FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir kafka-python-ng requests
COPY karar_servisi.py .
CMD ["python", "-u", "karar_servisi.py"]
