FROM python:3.12-alpine

RUN adduser -D -u 10001 appuser

WORKDIR /app
COPY app.py test_app.py ./

ENV PORT=8080 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER 10001:10001
EXPOSE 8080

CMD ["python3", "app.py"]
