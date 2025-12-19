"""
AeroValue API - Aircraft valuation endpoints.
"""

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
from pydantic import BaseModel, Field

from agents.agents import (
    AdvisoryAgent, ValuationAgent, MarketAnalystAgent, 
    RiskAssessorAgent, AircraftInfo
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Request/Response models
class ValuationRequest(BaseModel):
    registration: str
    aircraft_type: str
    manufacturer: str
    model: str
    year_of_manufacture: int
    total_hours: int = 0
    total_cycles: int = 0
    hours_to_next_c_check: int = 5000
    msn: Optional[str] = None
    engine_type: Optional[str] = None

class MarketRequest(BaseModel):
    aircraft_type: str
    current_value: int = 30_000_000

class RiskRequest(BaseModel):
    aircraft: ValuationRequest
    operator: Optional[Dict[str, Any]] = {}

class AdvisoryRequest(BaseModel):
    query_type: str = "full_analysis"
    registration: Optional[str] = None
    aircraft_type: Optional[str] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    year_of_manufacture: Optional[int] = None
    total_hours: Optional[int] = 0
    total_cycles: Optional[int] = 0
    hours_to_next_c_check: Optional[int] = 5000
    asking_price: Optional[int] = None
    operator: Optional[Dict[str, Any]] = {}

class BuyDecisionRequest(BaseModel):
    registration: str
    aircraft_type: str
    manufacturer: str
    model: str
    year_of_manufacture: int
    total_hours: int
    total_cycles: int
    hours_to_next_c_check: int
    asking_price: int
    operator: Optional[Dict[str, Any]] = {}


# Agents
agents = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Initializing agents...")
    agents['advisory'] = AdvisoryAgent()
    agents['valuation'] = ValuationAgent()
    agents['market'] = MarketAnalystAgent()
    agents['risk'] = RiskAssessorAgent()
    logger.info("Agents ready")
    yield
    # Shutdown
    logger.info("Shutting down")


app = FastAPI(
    title="AeroValue API",
    description="AI-powered aircraft valuation platform",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

security = HTTPBearer(auto_error=False)


# Health
@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "agents": list(agents.keys())
    }


# Valuation endpoints
@app.post("/api/v1/valuations")
async def create_valuation(request: ValuationRequest):
    """Get aircraft valuation."""
    try:
        result = await agents['valuation'].run(request.dict())
        return result.dict()
    except Exception as e:
        logger.error(f"Valuation error: {e}")
        raise HTTPException(500, str(e))


@app.get("/api/v1/valuations/types")
async def get_supported_types():
    """List supported aircraft types."""
    return {
        "types": [
            "B737-800", "B737 MAX 8", "B737-900ER",
            "A319-100", "A320-200", "A320neo", "A321-200", "A321neo",
            "B777-200ER", "B777-300ER", "B787-8", "B787-9",
            "A330-300", "A330-900neo", "A350-900", "A350-1000",
            "E190-E2", "E195-E2"
        ]
    }


# Market endpoints
@app.post("/api/v1/market/analysis")
async def market_analysis(request: MarketRequest):
    """Get market analysis."""
    try:
        result = await agents['market'].run(request.dict())
        return result.dict()
    except Exception as e:
        logger.error(f"Market analysis error: {e}")
        raise HTTPException(500, str(e))


@app.get("/api/v1/market/trends/{aircraft_type}")
async def market_trends(aircraft_type: str):
    """Get value trends for aircraft type."""
    # In production, query from database
    return {
        "aircraft_type": aircraft_type,
        "trends": {
            "3m": 1.2,
            "6m": 2.8,
            "12m": 5.3,
            "24m": 8.1
        }
    }


# Risk endpoints
@app.post("/api/v1/risk/assessment")
async def risk_assessment(request: RiskRequest):
    """Get risk assessment."""
    try:
        result = await agents['risk'].run({
            "aircraft": request.aircraft.dict(),
            "operator": request.operator
        })
        return result.dict()
    except Exception as e:
        logger.error(f"Risk assessment error: {e}")
        raise HTTPException(500, str(e))


# Advisory endpoints
@app.post("/api/v1/advisory/query")
async def advisory_query(request: AdvisoryRequest):
    """Query the AI advisory agent."""
    try:
        result = await agents['advisory'].run(request.dict())
        return result
    except Exception as e:
        logger.error(f"Advisory error: {e}")
        raise HTTPException(500, str(e))


@app.post("/api/v1/advisory/should-i-buy")
async def should_i_buy(request: BuyDecisionRequest):
    """Get buy/no-buy recommendation."""
    try:
        data = request.dict()
        data['query_type'] = 'should_i_buy'
        result = await agents['advisory'].run(data)
        return result
    except Exception as e:
        logger.error(f"Advisory error: {e}")
        raise HTTPException(500, str(e))


# Analytics endpoints
@app.get("/api/v1/analytics/dashboard")
async def dashboard_summary():
    """Get dashboard summary metrics."""
    return {
        "fleet_tracked": 1247,
        "total_value": 48_500_000_000,
        "avg_confidence": 0.87,
        "market_sentiment": "Bullish",
        "valuations_today": 156,
        "alerts": 3
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
