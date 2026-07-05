FROM python:3.11-slim

WORKDIR /app

# Install Python dependencies first so Docker can cache this layer.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# On startup: apply DB migrations, load demo data, then run the dev server.
CMD ["sh", "-c", "python manage.py migrate && python manage.py seed_all && python manage.py runserver 0.0.0.0:8000"]
