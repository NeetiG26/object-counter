# Object counter tasks. Run `make help` to list them.
# Works on macOS and Linux (on Windows, use WSL). Needs Python 3.11+ and Docker.

SHELL := /bin/bash
PYTHON ?= python3
VENV := .venv
BIN := $(VENV)/bin

TF_MODEL_URL := http://download.tensorflow.org/models/object_detection/ssd_mobilenet_v2_coco_2018_03_29.tar.gz
TF_MODEL_ARCHIVE_DIR := ssd_mobilenet_v2_coco_2018_03_29
TF_MODEL_FILE := tmp/model/ssd_mobilenet_v2/1/saved_model.pb
# torchvision downloads the weights, checks their hash and caches them in ~/.cache/torch.
TORCH_WEIGHTS_SCRIPT := from torchvision.models.detection import SSDLite320_MobileNet_V3_Large_Weights as W; \
	W.COCO_V1.get_state_dict(progress=True, check_hash=True); print('PyTorch weights ready')

# TF Serving threads (read by docker-compose.yml): one per physical core, macOS then Linux.
TFS_INTRA_OP_THREADS ?= $(shell sysctl -n hw.physicalcpu 2>/dev/null || nproc)

# Docker Compose v2: the `docker compose` plugin, or else the standalone `docker-compose`.
# Recursive (=), so Docker is only queried by the steps that use it.
COMPOSE = $(shell docker compose version >/dev/null 2>&1 && echo "docker compose" || \
	{ docker-compose version >/dev/null 2>&1 && echo docker-compose; })

# Setup hints differ between macOS (Darwin) and Linux.
ifeq ($(shell uname -s),Darwin)
  DOCKER_NOT_RUNNING := Docker is not running: start Docker Desktop, or run 'colima start'.
else
  DOCKER_NOT_RUNNING := Docker is not running, or you lack permission: run 'sudo systemctl start docker' (see 'Docker setup' in README.md).
endif

export PYTHONPATH := .
export TFS_INTRA_OP_THREADS

.DEFAULT_GOAL := help
.PHONY: help check setup dev prod test down

help: ## List the commands
	@grep -E '^[a-z]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  make %-6s %s\n", $$1, $$2}'

setup: check $(VENV)/.installed $(TF_MODEL_FILE) ## Install everything, download the models and start the services
	@echo "TensorFlow model ready: $(TF_MODEL_FILE)"
	$(BIN)/python -c "$(TORCH_WEIGHTS_SCRIPT)"
	$(COMPOSE) up -d --wait
	@echo "Waiting for TF Serving to load the model..."
	@for attempt in $$(seq 1 60); do \
	  curl -sf http://localhost:8501/v1/models/ssd_mobilenet_v2 | grep -q AVAILABLE && exit 0; \
	  sleep 2; \
	done; \
	echo "TF Serving did not become ready. See '$(COMPOSE) logs tfserving'."; exit 1
	@echo "Setup complete. Start the API with 'make dev' or 'make prod'."

dev: $(VENV)/.installed ## Start the API with fake services (no Docker needed)
	$(BIN)/python -m counter.entrypoints.webapp

# Asks for the model and the database, unless DETECTOR and COUNT_REPO are given,
# e.g. `make prod DETECTOR=torch COUNT_REPO=mongo`. Press Enter to accept the default.
prod: $(VENV)/.installed ## Start the API with the real services (asks which model and database to use)
	@detector="$(DETECTOR)"; count_repo="$(COUNT_REPO)"; \
	if [ -z "$$detector" ]; then read -p "Model: tfs (TensorFlow Serving) or torch (PyTorch) [tfs]: " detector; fi; \
	if [ -z "$$count_repo" ]; then read -p "Database: mongo or postgres [mongo]: " count_repo; fi; \
	detector=$${detector:-tfs}; count_repo=$${count_repo:-mongo}; \
	case "$$detector" in tfs|torch) ;; *) echo "Unknown model '$$detector'. Use tfs or torch."; exit 1;; esac; \
	case "$$count_repo" in mongo|postgres) ;; *) echo "Unknown database '$$count_repo'. Use mongo or postgres."; exit 1;; esac; \
	echo "Starting the API with DETECTOR=$$detector COUNT_REPO=$$count_repo"; \
	ENV=prod DETECTOR=$$detector COUNT_REPO=$$count_repo exec $(BIN)/python -m counter.entrypoints.webapp

test: $(VENV)/.installed ## Run the tests (no services needed)
	$(BIN)/pytest -v

down: ## Stop and remove all the containers (stored counts are kept)
	$(COMPOSE) down

# Run first by `make setup`: stops with the fix for anything that is missing.
check:
	@command -v $(PYTHON) >/dev/null || { echo "Python 3.11+ is required: https://www.python.org/downloads/"; exit 1; }
	@$(PYTHON) -c 'import sys; sys.exit(sys.version_info < (3, 11))' || \
	  { echo "Python 3.11+ is required, found $$($(PYTHON) --version). Install it, or run e.g. 'make setup PYTHON=python3.12'."; exit 1; }
	@command -v docker >/dev/null || { echo "Docker is not installed. See 'Docker setup' in README.md for macOS and Linux."; exit 1; }
	@docker info >/dev/null 2>&1 || { echo "$(DOCKER_NOT_RUNNING)"; exit 1; }
	@[ -n "$(COMPOSE)" ] || { echo "Docker Compose v2 is not installed. See 'Docker setup' in README.md for macOS and Linux."; exit 1; }
	@echo "Prerequisites OK: $$($(PYTHON) --version), Docker, $(COMPOSE)."

# Creates the virtualenv; reinstalls only when requirements.txt changes.
$(VENV)/.installed: requirements.txt
	test -d $(VENV) || $(PYTHON) -m venv $(VENV)
	$(BIN)/pip install -r requirements.txt
	touch $@

# Downloads the TensorFlow model; skipped when it is already there.
$(TF_MODEL_FILE):
	mkdir -p $(dir $@)
	curl -fL -o tmp/model.tar.gz $(TF_MODEL_URL)
	tar -xzf tmp/model.tar.gz -C tmp
	mv tmp/$(TF_MODEL_ARCHIVE_DIR)/saved_model/saved_model.pb $@
	rm -rf tmp/model.tar.gz tmp/$(TF_MODEL_ARCHIVE_DIR)
