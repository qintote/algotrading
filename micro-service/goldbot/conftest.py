"""pytest conftest — stubs MetaTrader5 so tests run without a Windows MT5 install."""

import sys
import types
from unittest.mock import MagicMock

# Build a minimal mock MT5 module before anything else imports it
_mt5 = types.ModuleType("MetaTrader5")

# Order type constants
_mt5.ORDER_TYPE_BUY = 0
_mt5.ORDER_TYPE_SELL = 1
_mt5.TRADE_ACTION_DEAL = 1
_mt5.TRADE_ACTION_SLTP = 6
_mt5.ORDER_TIME_GTC = 1
_mt5.ORDER_FILLING_IOC = 1
_mt5.TRADE_RETCODE_DONE = 10009

# Timeframe constants (numeric values MT5 uses)
_mt5.TIMEFRAME_D1 = 16408
_mt5.TIMEFRAME_H4 = 16388
_mt5.TIMEFRAME_H1 = 16385
_mt5.TIMEFRAME_M15 = 15
_mt5.TIMEFRAME_M5 = 5
_mt5.TIMEFRAME_M1 = 1

# Functions — all return safe defaults
_mt5.initialize = MagicMock(return_value=True)
_mt5.shutdown = MagicMock()
_mt5.last_error = MagicMock(return_value=(0, "OK"))
_mt5.terminal_info = MagicMock(return_value=MagicMock())
_mt5.account_info = MagicMock(return_value=None)
_mt5.symbol_info = MagicMock(return_value=None)
_mt5.symbol_info_tick = MagicMock(return_value=None)
_mt5.symbol_select = MagicMock(return_value=True)
_mt5.copy_rates_from_pos = MagicMock(return_value=None)
_mt5.positions_get = MagicMock(return_value=[])
_mt5.order_send = MagicMock(return_value=None)

sys.modules["MetaTrader5"] = _mt5
