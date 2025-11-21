# AutonomyLabs Data AI Pipelines

Product recommendation system using AI to generate consumer-friendly prompts and provide intelligent product recommendations.

## Environment Variables

**Required**: Copy and configure environment variables:
```bash
cp .env.example .env
```

Then edit `.env` with your API keys:
```
OPENAI_API_KEY=your_openai_key_here
```

## Dependencies

### macOS Installing Python
Install [Homebrew](https://brew.sh) package manager:
```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

Install Python 3.13:
```bash
brew install python@3.13
```

### Python Environment
Install [UV](https://astral.sh/uv) Python package manager:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Create virtual environment and install dependencies:
```bash
uv sync --dev
```

### Docker and Docker Compose
Install [Docker Desktop for macOS](https://docs.docker.com/desktop/mac/install/)

Verify installation:
```bash
docker --version
docker compose --version
```

## Running

### Start Services
```bash
# Start PostgreSQL and Grafana services
make up
```

This command starts:
- PostgreSQL database (port 5432)
- Grafana dashboard (port 3000) - Access at http://localhost:3000

### Generate Prompts
```bash
# Generate consumer-friendly prompts from product attributes
uv run acp-generate-prompts.py "running shoes" --num-prompts 3

# Use custom input file
uv run acp-generate-prompts.py "laptops" --attributes-file ./tmp/input/custom.csv
```

**Input files location**: `./tmp/input/`
- Default: `attributes.csv`
- Required columns: 
  - `Attribute`: The product attribute name
  - `Values`: Space or newline-separated list of specific values (optional)
  - `Why`: Why shoppers care about this attribute
  - `Possible queries`: Example search queries
  - `Attribute Explanation`: Detailed explanation of the attribute
- Sample files available in `./tmp/input/` directory

**Value Permutation**: When the `Values` column contains multiple values, the system automatically generates prompts for each value separately. For example:
- Attribute: "weight", Values: "200_g 300_g 400_g"
- Results in prompts for: (weight, 200_g), (weight, 300_g), (weight, 400_g)

### Run Product Recommendations
```bash
# Test with specific prompt ID
uv run acp-test-openai.py "running shoes" --prompt-id <UUID_FROM_PROMPTS_TABLE>

# Example workflow:
# 1. Generate prompts first
uv run acp-generate-prompts.py "running shoes"

# 2. Get prompt IDs from database
docker compose exec postgres psql -U postgres -d data_ai_pipelines -c "SELECT prompt_id, attribute, attribute_value, prompt FROM prompts LIMIT 5;"

# 3. Run recommendation test
uv run acp-test-openai.py "running shoes" --prompt-id "your-prompt-uuid-here"
```

### Run All Prompts
```bash
# Process all prompts in database for a product category
uv run acp-test-openai.py "running shoes"
```

## Data Export

### Database Backup
```bash
# Create timestamped backup
make backup

# Restore from backup (interactive file selection)
make backup-restore
```

### Export to CSV
```bash
# Export all database tables to CSV files
make export-csv

# Remove CSV exports
make clean-csv
```

**Export location**: `./tmp/csv-exports/`

## Make Targets

| Target | Description |
|--------|-------------|
| `make up` | Start PostgreSQL and Grafana services |
| `make down` | Stop all services |
| `make status` | Show service status |
| `make restart` | Restart all services |
| `make backup` | Create timestamped database backup |
| `make backup-restore` | Restore database from backup (interactive) |
| `make export-csv` | Export all tables to CSV with timestamps |
| `make clean-csv` | Remove all CSV export files |
| `make lint` | Run ruff linter with auto-fix |


## Database Access

### Connect to Database
```bash
# Interactive PostgreSQL shell
docker compose exec postgres psql -U postgres -d data_ai_pipelines

# View all tables
docker compose exec postgres psql -U postgres -d data_ai_pipelines -c "\dt"

# View specific table data
docker compose exec postgres psql -U postgres -d data_ai_pipelines -c "SELECT * FROM prompts LIMIT 5;"
```
