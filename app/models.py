from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

class HoldingModel(BaseModel):
    id: Optional[int] = None
    broker: str
    account_id: Optional[str] = None
    symbol: str
    name: str
    asset_class: str  # 'crypto', 'stock', 'etf', 'commodity', 'cash', 'other'
    quantity: float
    currency: str = "EUR"
    cost_basis: float = 0.0
    cost_basis_eur: float = 0.0
    current_price: float = 0.0
    current_price_eur: float = 0.0
    current_value: float = 0.0
    current_value_eur: float = 0.0
    unrealized_pnl_eur: float = 0.0
    unrealized_pnl_percent: float = 0.0
    last_updated: Optional[str] = None

class TransactionModel(BaseModel):
    id: Optional[int] = None
    external_id: Optional[str] = None
    broker: str
    timestamp: str
    type: str  # 'BUY', 'SELL', 'DIVIDEND', 'DEPOSIT', 'WITHDRAWAL', 'FEE'
    symbol: str
    name: str
    asset_class: str
    quantity: float = 0.0
    price: float = 0.0
    price_currency: str = "EUR"
    total_amount: float = 0.0
    fee: float = 0.0
    fee_currency: str = "EUR"
    realized_pnl_eur: float = 0.0
    notes: Optional[str] = None

class ManualHoldingCreate(BaseModel):
    symbol: str
    name: str
    asset_class: str
    quantity: float
    currency: str = "EUR"
    cost_basis: float = 0.0
    current_price: float = 0.0

class PortfolioSummary(BaseModel):
    total_net_worth_eur: float
    total_cost_basis_eur: float
    total_unrealized_pnl_eur: float
    total_unrealized_pnl_percent: float
    total_realized_pnl_eur: float
    
    # By broker
    bitpanda_total_eur: float
    ibkr_total_eur: float
    manual_total_eur: float
    
    # By asset class
    crypto_total_eur: float
    stock_total_eur: float
    commodity_total_eur: float
    cash_total_eur: float
    other_total_eur: float

    # Status
    bitpanda_connected: bool
    ibkr_connected: bool
    last_bitpanda_sync: Optional[str] = None
    last_ibkr_sync: Optional[str] = None
    last_updated: str

class BitpandaCredentials(BaseModel):
    api_key: str

class IBKRCredentials(BaseModel):
    token: str
    query_id: str

class SettingsUpdate(BaseModel):
    base_currency: Optional[str] = "EUR"
    auto_refresh_minutes: Optional[int] = 15
