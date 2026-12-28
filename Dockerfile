# Psychland Yard in a container. Build: docker build -t psychland-yard .
# Run:   docker run -d -p 5000:5000 -e GAME_HOST=<this machine's name or IP> psychland-yard
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt requirements.txt
RUN pip3 install --no-cache-dir -r requirements.txt

COPY . .

ENV PORT=5000
EXPOSE 5000

# The same entry point as `python app.py`: Flask-SocketIO's server, not `flask run`.
CMD ["python3", "app.py"]
