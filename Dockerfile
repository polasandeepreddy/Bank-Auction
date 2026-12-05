# The website in a container. Its database is the cloud one named in .env.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000
# Django's development server: right for this computer, not for a public website.
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
