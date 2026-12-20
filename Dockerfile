FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY field_voice field_voice

EXPOSE 8080
CMD ["uvicorn", "field_voice.app:app", "--host", "0.0.0.0", "--port", "8080"]
