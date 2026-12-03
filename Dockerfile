# syntax=docker/dockerfile:1
FROM kamenka/petrobot:python

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Copy only what the bot needs at runtime. Never copy .env, s3.py or the
# local tmp/ directory into the image: secrets stay on the host and are
# injected at run time (see env_file in docker-compose.yml).
COPY fonts/ ./fonts/
COPY img/ ./img/
COPY tih/ ./tih/
COPY audio/ ./audio/
COPY petrabot.py img.py db.py audio.py messages.py finder.sh ./

RUN mkdir -p db frames videos tmp

CMD ["python3", "petrabot.py"]
