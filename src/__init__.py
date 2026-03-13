"""smartTrader - Intelligent Automated Trading System"""

from src.data_pipeline import (
    MarketSnapshot,
    OptionsFlow,
    EarningsInfo,
    EconomicEvent,
    ShortData,
    get_market_snapshot,
    snapshot_to_dict,
)

from src.scrapers import (
    run_all_scrapers,
    result_to_dict,
    ScraperResult,
)

from src.broker import (
    AlpacaBroker,
    TradeOrder,
    Position,
    Portfolio,
)

from src.signals import (
    TradeSignal,
    generate_trade_signal,
    print_signal_report,
    signal_to_dict,
    ComponentScore,
)

from src.executor import (
    TradingExecutor,
)

from src.risk_manager import (
    RiskManager,
    RiskCheck,
    TradeRecord,
    DailyStats,
    EquityCurve,
)

from src.llm_brain import (
    BrainDecision,
    make_decision,
    build_trading_prompt,
    query_llm,
    parse_llm_response,
)

__version__ = "2.0.0"
__author__ = "Trading Bot Team"

__all__ = [
    # Data pipeline
    "MarketSnapshot",
    "OptionsFlow",
    "EarningsInfo",
    "EconomicEvent",
    "ShortData",
    "get_market_snapshot",
    "snapshot_to_dict",
    # Scrapers
    "run_all_scrapers",
    "result_to_dict",
    "ScraperResult",
    # Broker
    "AlpacaBroker",
    "TradeOrder",
    "Position",
    "Portfolio",
    # Signals
    "TradeSignal",
    "generate_trade_signal",
    "print_signal_report",
    "signal_to_dict",
    "ComponentScore",
    # Executor
    "TradingExecutor",
    # Risk Manager
    "RiskManager",
    "RiskCheck",
    "TradeRecord",
    "DailyStats",
    "EquityCurve",
    # LLM Brain
    "BrainDecision",
    "make_decision",
    "build_trading_prompt",
    "query_llm",
    "parse_llm_response",
]
