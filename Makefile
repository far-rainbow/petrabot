.PHONY: all python build update
all: update

IMAGE ?= kamenka/petrobot:latest

python:
	docker build --target dependencies --tag kamenka/petrobot:python .

build:
	docker build --tag $(IMAGE) .

update:
	git config pull.ff only
	git pull
	$(MAKE) build IMAGE=kamenka/petrobot:latest
	PETROBOT_IMAGE_ID=$$(docker images -q kamenka/petrobot:latest) docker compose -f docker-compose.yml up -d
	#docker image push kamenka/petrobot:latest
