"""Trade journal — logs every trade to a JSON file for reporting."""

import json
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional

GST = timezone(timedelta(hours=4))
_LOG_DIR = Path("logs")
_TRADE_LOG_FILE = _LOG_DIR / "trades.json"

logger = logging.getLogger(__name__)


class TradeLogger:
    """Persists trade records to a JSON file and provides summary statistics."""

    def __init__(self) -> None:
        _LOG_DIR.mkdir(exist_ok=True)
        self._trades: list[dict] = self._load()

    def log_entry(
        self,
        ticket: int,
        signal: dict,
        lot: float,
        entry_price: float,
        regime_state,
    ) -> None:
        """Record a new trade entry."""
        now = datetime.now(tz=GST)
        record = {
            "ticket": ticket,
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M:%S"),
            "direction": signal.get("signal", ""),
            "lots": lot,
            "entry": entry_price,
            "sl": signal.get("stop", 0),
            "tp1": signal.get("tp1", 0),
            "tp2": signal.get("tp2", 0),
            "exit": None,
            "pnl": None,
            "result": "OPEN",
            "r_multiple": None,
            "score": signal.get("score", 0),
            "reason": signal.get("reason", ""),
            "regime": regime_state.reason if regime_state else "",
            "session": regime_state.session if regime_state else "",
            "strategy_mode": signal.get("strategy_mode", ""),
            "atr": signal.get("atr", 0),
            "status_history": [],
        }
        self._trades.append(record)
        self._save()
        logger.debug("Trade entry logged: ticket %d", ticket)

    def log_exit(
        self,
        ticket: int,
        exit_price: float,
        result: str,
        pnl: float,
    ) -> None:
        """Update the trade record with exit details.

        Args:
            result: "WIN", "LOSS", "BE", "PARTIAL"
        """
        record = self._find(ticket)
        if record is None:
            logger.warning("log_exit: ticket %d not found in trade log", ticket)
            return

        record["exit"] = exit_price
        record["pnl"] = round(pnl, 2)
        record["result"] = result

        # Calculate R-multiple
        entry = record["entry"]
        sl = record["sl"]
        if entry and sl and sl != entry:
            risk = abs(entry - sl)
            pnl_pts = (exit_price - entry) if record["direction"] == "BUY" else (entry - exit_price)
            record["r_multiple"] = round(pnl_pts / risk, 2) if risk > 0 else 0
        else:
            record["r_multiple"] = 0

        self._save()
        logger.debug("Trade exit logged: ticket %d result=%s pnl=%.2f", ticket, result, pnl)

    def update_position_status(self, position) -> None:
        """Update a live position's floating P&L in the trade log."""
        record = self._find(position.ticket)
        if record is None:
            return

        record["status_history"].append(
            {
                "time": datetime.now(tz=GST).strftime("%H:%M:%S"),
                "price": position.price_current,
                "pnl": round(position.profit, 2),
            }
        )
        # Keep only last 50 status updates to prevent unbounded growth
        record["status_history"] = record["status_history"][-50:]
        self._save()

    def get_today_trades(self) -> list[dict]:
        """Return all trades for today (GST)."""
        today = datetime.now(tz=GST).strftime("%Y-%m-%d")
        return [t for t in self._trades if t.get("date") == today]

    def get_all_trades(self) -> list[dict]:
        """Return all trade records."""
        return list(self._trades)

    def get_summary_stats(self, trades: Optional[list[dict]] = None) -> dict:
        """Compute performance statistics over the provided (or all) trades."""
        if trades is None:
            trades = self._trades

        closed = [t for t in trades if t["result"] not in ("OPEN", None)]
        wins = [t for t in closed if t["result"] == "WIN"]
        losses = [t for t in closed if t["result"] == "LOSS"]
        total = len(closed)

        win_rate = len(wins) / total * 100 if total > 0 else 0
        total_pnl = sum(t.get("pnl") or 0 for t in closed)

        win_pnl = sum(t.get("pnl") or 0 for t in wins)
        loss_pnl = abs(sum(t.get("pnl") or 0 for t in losses))
        profit_factor = win_pnl / loss_pnl if loss_pnl > 0 else float("inf")

        r_multiples = [t.get("r_multiple") or 0 for t in closed]
        avg_r = sum(r_multiples) / len(r_multiples) if r_multiples else 0

        best = max((t.get("pnl") or 0 for t in closed), default=0)
        worst = min((t.get("pnl") or 0 for t in closed), default=0)

        return {
            "total_trades": total,
            "wins": len(wins),
            "losses": len(losses),
            "win_rate": round(win_rate, 1),
            "total_pnl": round(total_pnl, 2),
            "best_trade": round(best, 2),
            "worst_trade": round(worst, 2),
            "avg_r_multiple": round(avg_r, 2),
            "profit_factor": round(profit_factor, 2),
        }

    def _find(self, ticket: int) -> Optional[dict]:
        for trade in self._trades:
            if trade["ticket"] == ticket:
                return trade
        return None

    def _load(self) -> list[dict]:
        if not _TRADE_LOG_FILE.exists():
            return []
        try:
            return json.loads(_TRADE_LOG_FILE.read_text())
        except Exception as exc:
            logger.warning("Could not load trade log: %s", exc)
            return []

    def _save(self) -> None:
        try:
            _TRADE_LOG_FILE.write_text(json.dumps(self._trades, indent=2))
        except Exception as exc:
            logger.error("Failed to save trade log: %s", exc)
