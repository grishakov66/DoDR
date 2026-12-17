FROM python:3.12-slim
WORKDIR /app
COPY main.py index.html ./
RUN pip install --no-cache-dir tzdata
CMD ["python", "-u", "main.py"]
