FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir ytmusicapi
COPY import_playlists.py .
CMD ["python", "import_playlists.py"]