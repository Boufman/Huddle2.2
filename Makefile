.PHONY: help dev dev-backend dev-frontend install install-backend install-frontend \
        test test-cov lint build docker-dev docker-prod docker-stop clean setup-env \
        health seed

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ── Development ───────────────────────────────────────────────────────────────
install: install-backend install-frontend ## Install all dependencies

install-backend: ## Install Python dependencies
	cd backend && pip install -r requirements.txt

install-frontend: ## Install Node dependencies
	cd frontend && npm install

dev-backend: ## Start FastAPI backend (port 8000)
	cd backend && uvicorn server:app --reload --host 0.0.0.0 --port 8000

dev-frontend: ## Start Vite frontend (port 5173)
	cd frontend && npm run dev

dev: ## Start both backend and frontend (run in separate terminals)
	@echo "Run in separate terminals:"
	@echo "  make dev-backend"
	@echo "  make dev-frontend"

# ── Testing ───────────────────────────────────────────────────────────────────
test: ## Run backend tests
	cd backend && pytest -v --tb=short

test-cov: ## Run tests with coverage report
	cd backend && pytest --cov=. --cov-report=html --cov-report=term-missing

# ── Build ─────────────────────────────────────────────────────────────────────
build-frontend: ## Build frontend for production
	cd frontend && npm run build

# ── Docker ───────────────────────────────────────────────────────────────────
docker-dev: ## Start development stack with Docker Compose
	docker-compose up --build

docker-prod: ## Start production stack with Docker Compose
	docker-compose -f docker-compose.prod.yml up --build -d

docker-stop: ## Stop Docker Compose
	docker-compose down

# ── Utilities ─────────────────────────────────────────────────────────────────
clean: ## Clean build artifacts
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null; true
	find . -type f -name "*.pyc" -delete 2>/dev/null; true
	rm -rf frontend/dist frontend/node_modules/.vite 2>/dev/null; true

setup-env: ## Create .env from template
	@if [ ! -f backend/.env ]; then \
		cp backend/.env.example backend/.env && \
		echo "✅ Created backend/.env — edit it with your settings"; \
	else \
		echo "⚠️  backend/.env already exists"; \
	fi

health: ## Check API health (backend must be running)
	@curl -s http://localhost:8000/api/health | python3 -m json.tool

# ── FIX #2: Seed a dummy user for local dev/testing ──────────────────────────
# Creates demo@huddle.local / demo1234 via the /api/auth/seed-demo endpoint.
# Only works when ENV != production. Backend must already be running.
seed: ## Create a demo user for local testing (backend must be running)
	@echo "→ Creating demo user..."
	@curl -s -X POST http://localhost:8000/api/auth/seed-demo \
		-H "Content-Type: application/json" | python3 -m json.tool
	@echo ""
	@echo "→ Log in and get a token:"
	@echo "  curl -s -X POST http://localhost:8000/api/auth/login \\"
	@echo "    -H 'Content-Type: application/json' \\"
	@echo "    -d '{\"email\":\"demo@huddle.local\",\"password\":\"demo1234\"}' | python3 -m json.tool"
