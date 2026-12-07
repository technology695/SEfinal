FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt waitress
COPY app ./app
COPY scripts ./scripts
COPY launcher.py ./launcher.py
ENV CONTAINER_MODE=1 UPLOAD_FOLDER=/data/uploads
EXPOSE 5000
CMD ["python", "launcher.py"]
