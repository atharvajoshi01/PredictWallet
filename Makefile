.PHONY: run test build clean setup dev frontend backend

# --- Setup ---
setup:
	cd backend && pip install -r requirements.txt
	cd frontend && npm install

# --- Development ---
dev:
	@echo "Start backend and frontend in separate terminals:"
	@echo "  Terminal 1: make backend"
	@echo "  Terminal 2: make frontend"

backend:
	cd backend && uvicorn app.main:app --reload --port 5001

frontend:
	cd frontend && npm run dev

# --- Testing ---
test:
	cd backend && python -m pytest tests/ --tb=short -q

test-verbose:
	cd backend && python -m pytest tests/ -v --tb=short

# --- Docker ---
build:
	docker compose build

up:
	docker compose up -d

down:
	docker compose down

# --- Utilities ---
clean:
	rm -f backend/predictwallet.db
	rm -rf backend/chroma_db
	rm -rf backend/ml/artifacts/categorizer
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true

format:
	cd frontend && npm run build
