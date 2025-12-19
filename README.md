# AeroValue

AI-powered aircraft valuation platform for aviation finance professionals.

## What it does

- **Instant valuations** - Get market values for 25+ aircraft types in seconds
- **AI appraisal agents** - LLM-powered analysis with natural language queries
- **Market intelligence** - Real-time supply/demand tracking and forecasting
- **Risk scoring** - Multi-factor assessment across asset, operator, and market dimensions

## Tech stack

**Backend**: Python 3.11, FastAPI, PostgreSQL, Redis  
**ML/AI**: LangChain, OpenAI GPT-4, XGBoost, scikit-learn  
**Infra**: Docker, Kubernetes, Terraform (AWS)  
**Frontend**: Streamlit, Plotly

## Quick start

```bash
git clone https://github.com/hadiyaqoobi/aerovalue.git
cd aerovalue

# Setup
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # Add your API keys

# Run database migrations
psql -f sql/schemas/001_core_schema.sql

# Start API
uvicorn python.api.main:app --reload
```

## Docker

```bash
cd docker && docker-compose up -d
```

## Project structure

```
aerovalue/
├── python/
│   ├── api/           # FastAPI endpoints
│   ├── agents/        # LangChain AI agents
│   └── models/        # ML valuation models
├── sql/
│   ├── schemas/       # Star schema DDL
│   ├── procedures/    # Stored procs
│   └── views/         # Analytics views
├── dashboards/        # Streamlit app
├── kubernetes/        # K8s manifests
└── terraform/         # AWS infra
```

## API examples

**Get valuation:**
```bash
curl -X POST http://localhost:8000/api/v1/valuations \
  -H "Content-Type: application/json" \
  -d '{"aircraft_type": "B737-800", "year": 2015, "hours": 32000}'
```

**Ask the AI agent:**
```bash
curl -X POST http://localhost:8000/api/v1/advisory/query \
  -d '{"query": "Should I buy this 8-year-old A321neo at $52M?"}'
```

## Database schema

Star schema with 6 dimensions (aircraft, type, org, geography, date, engine) and 4 fact tables (valuation, transaction, utilization, market indicators). Includes ML feature store.

## AI Agents

Five specialized agents built with LangChain:

1. **DataCollector** - Aggregates FAA registry, market feeds, economic data
2. **ValuationAgent** - ML ensemble + LLM reasoning for valuations
3. **MarketAnalyst** - Supply/demand analysis and forecasting
4. **RiskAssessor** - Multi-factor risk scoring
5. **AdvisoryAgent** - Orchestrator with "should I buy?" recommendations

## License

MIT
