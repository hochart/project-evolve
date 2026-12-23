FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8765

CMD ["python3", "node_server.py", "serve", "--db", "/data/evolve_memory.db", "--host", "0.0.0.0", "--port", "8765"]
