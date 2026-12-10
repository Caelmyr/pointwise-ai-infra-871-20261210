FROM python:3.11-slim
WORKDIR /app
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 APP_DB=/state/desk.sqlite3
COPY src src
COPY sample_data sample_data
COPY tests tests
EXPOSE 8080
CMD ["python3", "-m", "press_tally", "serve", "--host", "0.0.0.0"]
