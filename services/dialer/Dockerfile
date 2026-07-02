FROM python:3.12-slim
WORKDIR /service
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
COPY services/dialer/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services/dialer/dialer_app dialer_app
EXPOSE 8000
CMD ["uvicorn", "dialer_app.main:app", "--host", "0.0.0.0", "--port", "8000"]
