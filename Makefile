.PHONY: help build run test clean deploy logs status

# Default target
help:
	@echo "Agentic Course Builder - Deployment Commands"
	@echo ""
	@echo "Local Development:"
	@echo "  make build       - Build Docker image"
	@echo "  make run         - Run with Docker Compose"
	@echo "  make stop        - Stop Docker Compose"
	@echo "  make logs        - View application logs"
	@echo "  make clean       - Remove containers and volumes"
	@echo ""
	@echo "fly.io Deployment:"
	@echo "  make deploy      - Deploy to fly.io"
	@echo "  make fly-logs    - View fly.io logs"
	@echo "  make fly-status  - Check fly.io status"
	@echo "  make fly-open    - Open application in browser"
	@echo ""
	@echo "Testing:"
	@echo "  make test        - Run tests"
	@echo "  make health      - Check health endpoint"

# Docker commands
build:
	docker-compose build

run:
	docker-compose up -d
	@echo "Waiting for services to start..."
	@sleep 5
	@echo "Application running at http://localhost:8000"
	@echo "API docs at http://localhost:8000/docs"

stop:
	docker-compose down

logs:
	docker-compose logs -f app

clean:
	docker-compose down -v
	docker system prune -f

# Health check
health:
	@curl -s http://localhost:8000/health | python3 -m json.tool

# fly.io commands
deploy:
	flyctl deploy

fly-logs:
	flyctl logs -a agentic-course-builder

fly-status:
	flyctl status -a agentic-course-builder

fly-open:
	flyctl open -a agentic-course-builder

fly-secrets:
	@echo "Current secrets:"
	flyctl secrets list -a agentic-course-builder

# Testing
test:
	pytest tests/ -v

# Setup
setup:
	@echo "Setting up environment..."
	@if [ ! -f .env ]; then \
		cp .env.example .env; \
		echo "Created .env file. Please edit it with your API keys."; \
	else \
		echo ".env file already exists."; \
	fi

# Install dependencies locally
install:
	pip install -e ".[dev]"

# Format code
format:
	ruff format src/ tests/
	ruff check --fix src/ tests/

# Type check
typecheck:
	mypy src/

# All checks
check: format typecheck test
