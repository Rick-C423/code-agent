FROM node:22-alpine AS frontend

WORKDIR /app
COPY frontend/package*.json frontend/
RUN cd frontend && npm install
COPY frontend frontend/
RUN cd frontend && npm run build

FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=frontend /app/app/static/vue ./app/static/vue
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
