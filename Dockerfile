FROM python:3.14-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py ./
COPY io_layer/ ./io_layer/
COPY ai_layer/ ./ai_layer/
COPY data_layer/ ./data_layer/

VOLUME /app/data

CMD ["python", "main.py"]
