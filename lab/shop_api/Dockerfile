FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir flask==3.0.3 gunicorn==23.0.0 "psycopg[binary]==3.2.3" redis==5.1.1 requests==2.32.3 prometheus-client==0.21.0
COPY app.py paygate.py ./
CMD ["gunicorn", "-b", "0.0.0.0:8000", "-w", "2", "app:app"]
