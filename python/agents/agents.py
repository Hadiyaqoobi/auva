"""
AI Agents for aircraft valuation using LangChain.
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from langchain.agents import AgentExecutor, create_openai_functions_agent
from langchain.memory import ConversationBufferWindowMemory
from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.tools import Tool
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class Recommendation(Enum):
    STRONG_BUY = "strong_buy"
    BUY = "buy"
    HOLD = "hold"
    SELL = "sell"
    PASS = "pass"


class AircraftInfo(BaseModel):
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
    current_operator: Optional[str] = None


class ValuationResult(BaseModel):
    aircraft_id: str
    valuation_date: datetime = Field(default_factory=datetime.utcnow)
    base_value: int
    current_market_value: int
    distressed_value: int
    part_out_value: int
    market_lease_rate: int
    confidence_score: float
    confidence_interval: Dict[str, int]
    value_factors: Dict[str, int]
    recommendation: Recommendation
    reasoning: str


class MarketAnalysis(BaseModel):
    aircraft_type: str
    analysis_date: datetime = Field(default_factory=datetime.utcnow)
    fleet_stats: Dict[str, int]
    storage_rate: float
    supply_demand_ratio: float
    market_sentiment: str
    liquidity_score: float
    value_trend_12m: float
    forecast_12m: int
    forecast_24m: int
    commentary: str
    risks: List[str]
    opportunities: List[str]


class RiskAssessment(BaseModel):
    aircraft_id: str
    overall_score: float
    scores: Dict[str, float]
    risk_rating: str
    factors: List[Dict[str, Any]]
    mitigations: List[str]


# Base agent class
class BaseAgent(ABC):
    def __init__(self, model: str = "gpt-4", temperature: float = 0.1):
        self.llm = ChatOpenAI(model=model, temperature=temperature)
        self.memory = ConversationBufferWindowMemory(k=10, return_messages=True)
    
    @abstractmethod
    async def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        pass


class DataCollectorAgent(BaseAgent):
    """Collects data from FAA registry, market feeds, and economic sources."""
    
    MOCK_FAA_DATA = {
        "N12345": {"msn": "28765", "type": "B737-800", "year": 2015, "owner": "ABC Leasing"},
    }
    
    async def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        task = input_data.get("task", "aircraft")
        
        if task == "aircraft":
            reg = input_data.get("registration", "N12345")
            return {
                "source": "FAA",
                "data": self.MOCK_FAA_DATA.get(reg, {"error": "not found"}),
                "timestamp": datetime.utcnow().isoformat()
            }
        
        elif task == "market":
            return {
                "source": "ch-aviation",
                "fleet_total": 4989,
                "in_service": 4102,
                "stored": 887,
                "orders": 0,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        elif task == "economic":
            return {
                "jet_fuel": 2.85,
                "fed_rate": 5.25,
                "gdp_growth": 2.8,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        return {"error": "unknown task"}


class ValuationAgent(BaseAgent):
    """ML-powered aircraft valuations with LLM reasoning."""
    
    BASE_VALUES = {
        "B737-800": 48_000_000, "B737 MAX 8": 58_000_000,
        "A320-200": 42_000_000, "A320neo": 55_000_000,
        "A321-200": 50_000_000, "A321neo": 65_000_000,
        "B787-9": 145_000_000, "A350-900": 155_000_000,
        "B777-300ER": 160_000_000,
    }
    
    DEP_RATES = {"Narrowbody": 0.04, "Widebody": 0.045, "Regional": 0.05}
    
    async def run(self, input_data: Dict[str, Any]) -> ValuationResult:
        aircraft = AircraftInfo(**input_data)
        
        # Get base value
        base_new = self.BASE_VALUES.get(aircraft.aircraft_type, 40_000_000)
        age = datetime.now().year - aircraft.year_of_manufacture
        
        # Determine category
        category = "Widebody" if any(x in aircraft.aircraft_type for x in ["787", "777", "A350", "A330"]) else "Narrowbody"
        dep_rate = self.DEP_RATES.get(category, 0.04)
        
        # Base depreciated value
        base_value = int(base_new * ((1 - dep_rate) ** age))
        
        # Hours adjustment (-$50 per hour variance from expected)
        expected_hours = age * 3500
        hours_adj = int(-(aircraft.total_hours - expected_hours) * 50)
        hours_adj = max(min(hours_adj, base_value * 0.1), -base_value * 0.1)
        
        # Maintenance adjustment
        if aircraft.hours_to_next_c_check > 4000:
            maint_adj = 500_000
        elif aircraft.hours_to_next_c_check > 2000:
            maint_adj = 0
        elif aircraft.hours_to_next_c_check > 500:
            maint_adj = -500_000
        else:
            maint_adj = -1_500_000
        
        # Market adjustment (neo premium, MAX discount)
        market_adj = 0
        if "neo" in aircraft.aircraft_type:
            market_adj = int(base_value * 0.05)
        elif "MAX" in aircraft.aircraft_type:
            market_adj = int(-base_value * 0.03)
        
        # Final values
        market_value = max(base_value + hours_adj + maint_adj + market_adj, int(base_new * 0.1))
        
        # Confidence based on data quality
        confidence = 0.85 if aircraft.msn else 0.75
        interval = int(market_value * 0.1 / confidence)
        
        # Recommendation logic
        if market_adj > 0:
            rec = Recommendation.SELL
        elif market_adj < 0:
            rec = Recommendation.BUY
        else:
            rec = Recommendation.HOLD
        
        # Use LLM for reasoning
        reasoning = await self._generate_reasoning(aircraft, age, base_value, market_value, rec)
        
        return ValuationResult(
            aircraft_id=aircraft.registration,
            base_value=base_value,
            current_market_value=market_value,
            distressed_value=int(market_value * 0.75),
            part_out_value=int(market_value * 0.65),
            market_lease_rate=int(market_value * 0.0085),
            confidence_score=confidence,
            confidence_interval={"low": market_value - interval, "high": market_value + interval},
            value_factors={"base": base_value, "hours": hours_adj, "maintenance": maint_adj, "market": market_adj},
            recommendation=rec,
            reasoning=reasoning
        )
    
    async def _generate_reasoning(self, aircraft, age, base, market, rec) -> str:
        prompt = f"""
        Provide a brief valuation summary for:
        - Aircraft: {aircraft.aircraft_type} ({aircraft.registration})
        - Age: {age} years, Hours: {aircraft.total_hours}
        - Base value: ${base:,}, Market value: ${market:,}
        - Recommendation: {rec.value}
        
        Keep it to 2-3 sentences.
        """
        response = await self.llm.ainvoke(prompt)
        return response.content


class MarketAnalystAgent(BaseAgent):
    """Market analysis and forecasting."""
    
    MARKET_DATA = {
        "B737-800": {"fleet": 4989, "active": 4102, "stored": 887, "orders": 0, "trend": 2.1},
        "B737 MAX 8": {"fleet": 1247, "active": 1180, "stored": 67, "orders": 3842, "trend": 5.3},
        "A320neo": {"fleet": 2156, "active": 2089, "stored": 67, "orders": 4521, "trend": 8.2},
        "A321neo": {"fleet": 1523, "active": 1478, "stored": 45, "orders": 3654, "trend": 12.5},
        "B787-9": {"fleet": 678, "active": 645, "stored": 33, "orders": 285, "trend": 6.8},
        "A350-900": {"fleet": 456, "active": 442, "stored": 14, "orders": 512, "trend": 8.5},
    }
    
    async def run(self, input_data: Dict[str, Any]) -> MarketAnalysis:
        ac_type = input_data.get("aircraft_type", "B737-800")
        current_value = input_data.get("current_value", 30_000_000)
        
        data = self.MARKET_DATA.get(ac_type, self.MARKET_DATA["B737-800"])
        
        storage_rate = data["stored"] / data["fleet"] * 100
        supply = data["stored"] + data["orders"] * 0.1
        demand = data["active"] * 0.05
        sd_ratio = supply / demand if demand > 0 else 1.0
        
        # Sentiment based on trend
        if data["trend"] > 8:
            sentiment = "Very Bullish"
        elif data["trend"] > 4:
            sentiment = "Bullish"
        elif data["trend"] > 0:
            sentiment = "Stable"
        else:
            sentiment = "Bearish"
        
        liquidity = max(0.3, 1 - storage_rate / 100)
        
        forecast_12m = int(current_value * (1 + data["trend"] / 100))
        forecast_24m = int(current_value * ((1 + data["trend"] / 100) ** 1.5))
        
        # LLM commentary
        commentary = await self._generate_commentary(ac_type, data, sentiment)
        
        return MarketAnalysis(
            aircraft_type=ac_type,
            fleet_stats={"total": data["fleet"], "active": data["active"], "stored": data["stored"], "orders": data["orders"]},
            storage_rate=round(storage_rate, 1),
            supply_demand_ratio=round(sd_ratio, 2),
            market_sentiment=sentiment,
            liquidity_score=round(liquidity, 2),
            value_trend_12m=data["trend"],
            forecast_12m=forecast_12m,
            forecast_24m=forecast_24m,
            commentary=commentary,
            risks=["Economic downturn", "Interest rate increases", "Fuel price volatility"],
            opportunities=["Emerging market growth", "Cargo conversion demand", "Production delays supporting values"]
        )
    
    async def _generate_commentary(self, ac_type, data, sentiment) -> str:
        prompt = f"""
        Brief market outlook for {ac_type}:
        - Fleet: {data['fleet']} total, {data['stored']} stored
        - Orders: {data['orders']}
        - Sentiment: {sentiment}
        
        2 sentences max.
        """
        response = await self.llm.ainvoke(prompt)
        return response.content


class RiskAssessorAgent(BaseAgent):
    """Multi-factor risk assessment."""
    
    CREDIT_SCORES = {"AAA": 5, "AA": 10, "A": 15, "BBB": 25, "BB": 40, "B": 55, "CCC": 70}
    
    async def run(self, input_data: Dict[str, Any]) -> RiskAssessment:
        aircraft = AircraftInfo(**input_data.get("aircraft", {}))
        operator = input_data.get("operator", {})
        
        age = datetime.now().year - aircraft.year_of_manufacture
        
        # Score components (0-100, higher = riskier)
        asset_risk = min(age * 3 + aircraft.total_hours / 2000, 100)
        market_risk = 30  # baseline
        
        credit = operator.get("credit_rating", "BB")
        operator_risk = self.CREDIT_SCORES.get(credit, 50)
        
        maint_risk = max(0, 80 - aircraft.hours_to_next_c_check / 100)
        regulatory_risk = 40 if "MAX" in aircraft.aircraft_type else 15
        
        # Weighted overall
        overall = (asset_risk * 0.25 + market_risk * 0.20 + operator_risk * 0.25 + 
                   maint_risk * 0.20 + regulatory_risk * 0.10)
        
        # Rating
        if overall < 25:
            rating = "Low"
        elif overall < 50:
            rating = "Medium"  
        elif overall < 75:
            rating = "High"
        else:
            rating = "Critical"
        
        factors = []
        if asset_risk > 40:
            factors.append({"category": "Asset", "issue": "High age/utilization", "severity": "Medium"})
        if operator_risk > 40:
            factors.append({"category": "Operator", "issue": f"Credit rating: {credit}", "severity": "Medium"})
        if maint_risk > 50:
            factors.append({"category": "Maintenance", "issue": "Check due soon", "severity": "High"})
        
        return RiskAssessment(
            aircraft_id=aircraft.registration,
            overall_score=round(overall, 1),
            scores={
                "asset": round(asset_risk, 1),
                "market": round(market_risk, 1),
                "operator": round(operator_risk, 1),
                "maintenance": round(maint_risk, 1),
                "regulatory": round(regulatory_risk, 1)
            },
            risk_rating=rating,
            factors=factors,
            mitigations=["Diversify operator exposure", "Monitor maintenance status", "Review credit regularly"]
        )


class AdvisoryAgent(BaseAgent):
    """Orchestrates all agents and provides investment recommendations."""
    
    def __init__(self):
        super().__init__()
        self.data_collector = DataCollectorAgent()
        self.valuator = ValuationAgent()
        self.market_analyst = MarketAnalystAgent()
        self.risk_assessor = RiskAssessorAgent()
    
    async def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        query_type = input_data.get("query_type", "full_analysis")
        
        if query_type == "full_analysis":
            return await self._full_analysis(input_data)
        elif query_type == "should_i_buy":
            return await self._should_i_buy(input_data)
        elif query_type == "market_outlook":
            result = await self.market_analyst.run(input_data)
            return result.dict()
        else:
            return await self._full_analysis(input_data)
    
    async def _full_analysis(self, data: Dict) -> Dict:
        val, mkt, risk = await asyncio.gather(
            self.valuator.run(data),
            self.market_analyst.run({"aircraft_type": data.get("aircraft_type"), "current_value": 30_000_000}),
            self.risk_assessor.run({"aircraft": data, "operator": data.get("operator", {})})
        )
        
        return {
            "type": "full_analysis",
            "aircraft": data.get("registration"),
            "valuation": val.dict(),
            "market": mkt.dict(),
            "risk": risk.dict(),
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def _should_i_buy(self, data: Dict) -> Dict:
        asking = data.get("asking_price", 0)
        
        val, risk = await asyncio.gather(
            self.valuator.run(data),
            self.risk_assessor.run({"aircraft": data, "operator": {}})
        )
        
        market_value = val.current_market_value
        risk_score = risk.overall_score
        ratio = asking / market_value if market_value > 0 else 1
        
        # Decision matrix
        if ratio < 0.90 and risk_score < 40:
            decision = "STRONG BUY"
            reason = "Priced well below market with low risk"
        elif ratio < 0.95 and risk_score < 50:
            decision = "BUY"
            reason = "Good value with acceptable risk"
        elif ratio < 1.05 and risk_score < 60:
            decision = "CONSIDER"
            reason = "Fair market price, moderate risk"
        elif ratio > 1.10 or risk_score > 70:
            decision = "PASS"
            reason = "Overpriced or high risk"
        else:
            decision = "NEGOTIATE"
            reason = "Try to negotiate 5-10% discount"
        
        return {
            "type": "should_i_buy",
            "decision": decision,
            "reason": reason,
            "asking_price": asking,
            "market_value": market_value,
            "price_vs_market": f"{(ratio - 1) * 100:+.1f}%",
            "risk_score": risk_score,
            "risk_rating": risk.risk_rating
        }


# Factory
def create_agent(agent_type: str) -> BaseAgent:
    agents = {
        "data": DataCollectorAgent,
        "valuation": ValuationAgent,
        "market": MarketAnalystAgent,
        "risk": RiskAssessorAgent,
        "advisory": AdvisoryAgent,
    }
    return agents.get(agent_type, AdvisoryAgent)()


async def main():
    agent = AdvisoryAgent()
    
    result = await agent.run({
        "query_type": "should_i_buy",
        "registration": "N12345",
        "aircraft_type": "B737-800",
        "manufacturer": "Boeing",
        "model": "737-800",
        "year_of_manufacture": 2015,
        "total_hours": 32000,
        "total_cycles": 18000,
        "hours_to_next_c_check": 3500,
        "asking_price": 31_000_000
    })
    
    print(result)


if __name__ == "__main__":
    asyncio.run(main())
