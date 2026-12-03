FROM python:3.12-slim

WORKDIR /app
COPY . .

RUN mkdir -p /app/data && chmod -R 777 /app/data

ENV PORT=7860
EXPOSE 7860

CMD ["python", "-u", "server.py"]
