"""
Example test cases for data pipeline
"""

import pytest
from datetime import datetime
from src.data_pipeline import (
    MarketSnapshot,
    OptionsFlow,
    EarningsInfo,
    ShortData,
)


class TestMarketSnapshot:
    """Tests for MarketSnapshot dataclass"""
    
    def test_snapshot_creation(self):
        """Test basic snapshot creation"""
        snapshot = MarketSnapshot(
            ticker="AAPL",
            timestamp=datetime.now(),
            price=150.0,
            volume=1000000,
        )
        assert snapshot.ticker == "AAPL"
        assert snapshot.price == 150.0
        assert snapshot.signal == "HOLD"  # default
    
    def test_options_flow_default(self):
        """Test OptionsFlow initialization"""
        flow = OptionsFlow()
        assert flow.put_call_ratio == 0.0
        assert flow.options_signal == "NEUTRAL"
        assert flow.unusual_calls == []
        assert flow.unusual_puts == []


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
