FROM python:3.12-slim
WORKDIR /app
RUN pip install ytmusicapi
COPY import_playlists.py .
CMD ["python", "import_playlists.py"]