# Makefile for Data AI Pipelines
# Compatible with Linux and macOS

.PHONY: help backup export-csv clean-csv up down logs status lint

# Default target
.DEFAULT_GOAL := help

# Variables
COMPOSE_FILE = docker-compose.yml
BACKUP_DIR = ./tmp/backup
CSV_EXPORT_DIR = ./tmp/csv-exports

# Load environment variables from .env file
include .env
export

DB_NAME = $(POSTGRES_DB)
DB_USER = $(POSTGRES_USER)

# Ensure directories exist
$(BACKUP_DIR):
	@mkdir -p $(BACKUP_DIR)

$(CSV_EXPORT_DIR):
	@mkdir -p $(CSV_EXPORT_DIR)

help: ## Show this help message
	@echo "Available targets:"
	@awk 'BEGIN {FS = ":.*##"} /^[a-zA-Z_-]+:.*##/ { printf "  %-15s %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

backup: $(BACKUP_DIR) ## Create a PostgreSQL database backup with timestamp
	@echo "Creating database backup..."
	@TIMESTAMP=$$(date +%Y%m%d_%H%M%S) && \
	docker compose exec postgres pg_dump -U $(DB_USER) -d $(DB_NAME) --verbose > $(BACKUP_DIR)/$(DB_NAME)_backup_$${TIMESTAMP}.sql && \
	echo "Backup created: $(BACKUP_DIR)/$(DB_NAME)_backup_$${TIMESTAMP}.sql"

export-csv: $(CSV_EXPORT_DIR) ## Export all database tables to CSV files with timestamp
	@echo "Exporting database tables to CSV..."
	@TIMESTAMP=$$(date +%Y%m%d_%H%M%S) && \
	TABLES=$$(docker compose exec -T postgres psql -U $(DB_USER) -d $(DB_NAME) -t -c "SELECT tablename FROM pg_tables WHERE schemaname = 'public';" | tr -d ' ') && \
	for table in $$TABLES; do \
		if [ ! -z "$$table" ]; then \
			echo "Exporting table: $$table"; \
			docker compose exec -T postgres psql -U $(DB_USER) -d $(DB_NAME) -c "\COPY $$table TO STDOUT WITH CSV HEADER" > $(CSV_EXPORT_DIR)/$${table}_$${TIMESTAMP}.csv; \
		fi; \
	done && \
	echo "CSV exports completed in: $(CSV_EXPORT_DIR)"

clean-csv: ## Remove all CSV export files
	@echo "Removing CSV export files..."
	@rm -rf $(CSV_EXPORT_DIR)/*.csv
	@echo "CSV export files removed"

up: ## Start all services
	@docker compose -f $(COMPOSE_FILE) up -d

down: ## Stop all services
	@docker compose -f $(COMPOSE_FILE) down

status: ## Show status of all services
	@docker compose -f $(COMPOSE_FILE) ps

restart: down up ## Restart all services

lint: ## Run ruff linter with auto-fix
	@echo "Running ruff linter with auto-fix..."
	@uv run ruff check --fix .
