FROM python:3.12-slim
WORKDIR /service
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
COPY services/whatsapp-rpa/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services/whatsapp-rpa/whatsapp_rpa_app whatsapp_rpa_app
EXPOSE 8100
CMD ["uvicorn", "whatsapp_rpa_app.main:app", "--host", "0.0.0.0", "--port", "8100"]
