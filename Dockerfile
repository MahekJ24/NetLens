FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY manage.py ./
COPY netlens/ netlens/
COPY inspector/ inspector/
USER 10001
EXPOSE 8000
CMD ["gunicorn","--bind","0.0.0.0:8000","--timeout","50","netlens.wsgi:application"]
