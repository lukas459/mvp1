# Makefile for Data AI Pipelines
# Compatible with Linux and macOS

.PHONY: help backup backup-restore export-csv clean-csv up down logs status lint migrate db-truncate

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

backup-restore: $(BACKUP_DIR) ## Restore database from a backup file (interactive selection)
	@echo "Available backup files:"
	@echo ""
	@ls -1 $(BACKUP_DIR)/*.sql 2>/dev/null | nl -w2 -s') ' | sed 's|$(BACKUP_DIR)/||g' || (echo "No backup files found in $(BACKUP_DIR)" && exit 1)
	@echo ""
	@printf "Enter the number of the backup to restore: "
	@read choice && \
	BACKUP_FILE=$$(ls -1 $(BACKUP_DIR)/*.sql 2>/dev/null | sed -n "$${choice}p") && \
	if [ -z "$$BACKUP_FILE" ]; then \
		echo "Invalid selection. Exiting." && exit 1; \
	fi && \
	echo "Selected backup: $$(basename $$BACKUP_FILE)" && \
	echo "" && \
	echo "⚠️  WARNING: This will DROP and recreate the database '$(DB_NAME)'" && \
	printf "Are you sure you want to continue? (y/N): " && \
	read confirm && \
	if [ "$$confirm" = "y" ] || [ "$$confirm" = "Y" ]; then \
		echo "Dropping and recreating database..." && \
		docker compose exec postgres psql -U $(DB_USER) -c "DROP DATABASE IF EXISTS $(DB_NAME);" && \
		docker compose exec postgres psql -U $(DB_USER) -c "CREATE DATABASE $(DB_NAME);" && \
		echo "Restoring from backup: $$(basename $$BACKUP_FILE)" && \
		docker compose exec -T postgres psql -U $(DB_USER) -d $(DB_NAME) < "$$BACKUP_FILE" && \
		echo "✅ Database restored successfully from $$(basename $$BACKUP_FILE)"; \
	else \
		echo "Restore cancelled."; \
	fi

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

migrate: ## Run all SQL migration scripts in docker/postgres/init/
	@echo "Running database migrations..."
	@for sql_file in docker/postgres/init/*.sql; do \
		if [ -f "$$sql_file" ]; then \
			echo "Running migration: $$(basename $$sql_file)"; \
			docker compose exec -T postgres psql -U $(DB_USER) -d $(DB_NAME) < "$$sql_file" 2>&1 | \
			while IFS= read -r line; do \
				case "$$line" in \
					*ERROR*) echo "  ❌ $$line" ;; \
					*NOTICE*|*already\ exists*) echo "  ⚠️  $$line" ;; \
					*ALTER\ TABLE*|*CREATE\ INDEX*|*COMMENT*|*INSERT*|*UPDATE*|*DELETE*) echo "  ✅ $$line" ;; \
					*) echo "  $$line" ;; \
				esac \
			done; \
		fi; \
	done
	@echo "✅ Migrations completed"

db-truncate: ## Truncate all tables in the database (removes all data)
	@echo "⚠️  WARNING: This will delete ALL data from the database '$(DB_NAME)'"
	@printf "Are you sure you want to continue? (y/N): "
	@read confirm && \
	if [ "$$confirm" = "y" ] || [ "$$confirm" = "Y" ]; then \
		echo "Truncating all tables..." && \
		TABLES=$$(docker compose exec -T postgres psql -U $(DB_USER) -d $(DB_NAME) -t -c "SELECT string_agg(tablename, ', ') FROM pg_tables WHERE schemaname = 'public';") && \
		if [ ! -z "$$TABLES" ]; then \
			docker compose exec -T postgres psql -U $(DB_USER) -d $(DB_NAME) -c "TRUNCATE $$TABLES CASCADE;" && \
			echo "✅ All tables truncated successfully"; \
		else \
			echo "No tables found to truncate"; \
		fi; \
	else \
		echo "Truncate cancelled."; \
	fi
