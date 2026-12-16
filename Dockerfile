FROM python:3.12.16-slim-trixie AS dependencies

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ffmpeg fortune fortunes-ru fortunes-bofh-excuses \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip \
    python3 -m pip install -r /requirements.txt

FROM dependencies AS bot

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
RUN mkdir -p db frames videos tmp

# Copy only what the bot needs at runtime. Never copy .env, s3.py or the
# local tmp/ directory into the image: secrets stay on the host and are
# injected at run time (see env_file in docker-compose.yml).
COPY audio/ ./audio/
COPY fonts/ ./fonts/
COPY img/ ./img/
COPY tih/ ./tih/
COPY petrabot.py img.py db.py audio.py messages.py finder.sh ./

CMD ["python3", "petrabot.py"]
