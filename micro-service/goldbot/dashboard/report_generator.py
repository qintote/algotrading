"""HTML trade journal generator with Charts.js and Bootstrap 5."""

import json
import logging
import subprocess
import sys
import webbrowser
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from string import Template
from typing import Optional

from logger.trade_log import TradeLogger

logger = logging.getLogger(__name__)

GST = timezone(timedelta(hours=4))

_TEMPLATE_PATH = Path(__file__).parent / "templates" / "report.html"
_OUTPUT_DIR = Path(__file__).parent


def _build_equity_curve(trades: list[dict], start_balance: float = 10000.0) -> dict:
    """Build cumulative equity curve data from trade records."""
    labels = []
    values = [start_balance]
    balance = start_balance

    for t in trades:
        if t.get("pnl") is not None and t["result"] not in ("OPEN",):
            balance += t["pnl"]
        labels.append(f"{t.get('date', '')} {t.get('time', '')}")
        values.append(round(balance, 2))

    return {"labels": labels, "values": values}


def _build_session_data(trades: list[dict]) -> dict:
    """Count wins per session."""
    sessions = defaultdict(lambda: {"wins": 0, "losses": 0})
    for t in trades:
        sess = t.get("session", "Unknown")
        if t["result"] == "WIN":
            sessions[sess]["wins"] += 1
        elif t["result"] == "LOSS":
            sessions[sess]["losses"] += 1

    labels = list(sessions.keys())
    return {
        "labels": labels,
        "wins": [sessions[s]["wins"] for s in labels],
        "losses": [sessions[s]["losses"] for s in labels],
    }


def _build_regime_data(trades: list[dict]) -> dict:
    """Count wins/losses per regime type."""
    regimes = defaultdict(lambda: {"wins": 0, "losses": 0})
    for t in trades:
        regime_label = (t.get("strategy_mode") or "Unknown")[:12]
        if t["result"] == "WIN":
            regimes[regime_label]["wins"] += 1
        elif t["result"] == "LOSS":
            regimes[regime_label]["losses"] += 1

    labels = list(regimes.keys())
    return {
        "labels": labels,
        "wins": [regimes[s]["wins"] for s in labels],
        "losses": [regimes[s]["losses"] for s in labels],
    }


def _build_dow_data(trades: list[dict]) -> dict:
    """Aggregate P&L by day of week."""
    days = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    pnl_by_day: dict[str, float] = {d: 0.0 for d in days}

    for t in trades:
        date_str = t.get("date", "")
        pnl = t.get("pnl") or 0
        try:
            dt = datetime.strptime(date_str, "%Y-%m-%d")
            day = days[dt.weekday()] if dt.weekday() < 5 else None
            if day:
                pnl_by_day[day] += pnl
        except ValueError:
            continue

    return {
        "labels": days,
        "pnl": [round(pnl_by_day[d], 2) for d in days],
    }


def _build_heatmap_html(trades: list[dict]) -> str:
    """Build an HTML heatmap table of P&L by hour × day of week."""
    days = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    hours = list(range(11, 25))  # 11:00–24:00 GST (active hours)

    grid: dict[str, dict[int, float]] = {d: {h: 0.0 for h in hours} for d in days}

    for t in trades:
        date_str = t.get("date", "")
        time_str = t.get("time", "00:00:00")
        pnl = t.get("pnl") or 0
        try:
            dt = datetime.strptime(date_str, "%Y-%m-%d")
            hour = int(time_str.split(":")[0])
            day = days[dt.weekday()] if dt.weekday() < 5 else None
            if day and hour in hours:
                grid[day][hour] += pnl
        except (ValueError, IndexError):
            continue

    # Find max abs value for color scaling
    all_values = [grid[d][h] for d in days for h in hours]
    max_val = max(abs(v) for v in all_values) if all_values else 1

    html_rows = []
    html_rows.append('<table class="table table-dark table-bordered table-sm" style="min-width:600px">')
    html_rows.append("<thead><tr><th>Hour</th>" + "".join(f"<th>{d}</th>" for d in days) + "</tr></thead><tbody>")

    for h in hours:
        row = f"<tr><td>{h:02d}:00</td>"
        for d in days:
            val = grid[d][h]
            intensity = int(abs(val) / max_val * 180) if max_val > 0 else 0
            if val > 0:
                bg = f"rgba(63,185,80,{intensity/255:.2f})"
            elif val < 0:
                bg = f"rgba(248,81,73,{intensity/255:.2f})"
            else:
                bg = "transparent"
            label = f"{val:+.0f}" if val != 0 else ""
            row += f'<td style="background:{bg};text-align:center;font-size:11px">{label}</td>'
        row += "</tr>"
        html_rows.append(row)

    html_rows.append("</tbody></table>")
    return "\n".join(html_rows)


def _simple_render(template_str: str, context: dict) -> str:
    """Minimal Jinja2-like renderer (avoids external dependency).

    Only handles {{ var }}, {% for %}, {% endfor %}, {% if %}, {% endif %},
    {{ val | tojson }}, {{ val | safe }}, and literal {% set %} blocks.
    Falls back to basic string replacement for simple cases.
    """
    try:
        from jinja2 import Environment, FileSystemLoader, select_autoescape  # type: ignore
        env = Environment(loader=FileSystemLoader(str(_TEMPLATE_PATH.parent)))
        tmpl = env.get_template(_TEMPLATE_PATH.name)
        return tmpl.render(**context)
    except ImportError:
        pass

    # Fallback: replace only simple {{ key }} patterns
    import re
    result = template_str
    for key, value in context.items():
        if isinstance(value, (str, int, float)):
            result = result.replace("{{ " + key + " }}", str(value))
    return result


def generate_daily_report(date: Optional[str] = None, start_balance: float = 10000.0) -> str:
    """Generate an HTML report for *date* (defaults to today).

    Returns the output file path.
    """
    if date is None:
        date = datetime.now(tz=GST).strftime("%Y-%m-%d")

    trade_logger = TradeLogger()
    all_trades = trade_logger.get_all_trades()
    day_trades = [t for t in all_trades if t.get("date") == date]
    stats = trade_logger.get_summary_stats(day_trades)

    return _render_report(date, day_trades, stats, start_balance, suffix=date)


def generate_full_report(start_balance: float = 10000.0) -> str:
    """Generate a full report covering all recorded trades.

    Returns the output file path.
    """
    trade_logger = TradeLogger()
    all_trades = trade_logger.get_all_trades()
    stats = trade_logger.get_summary_stats(all_trades)
    date = datetime.now(tz=GST).strftime("%Y-%m-%d")
    return _render_report(date, all_trades, stats, start_balance, suffix="full")


def _render_report(
    date: str,
    trades: list[dict],
    stats: dict,
    start_balance: float,
    suffix: str,
) -> str:
    """Build the HTML and write it to disk."""
    if not _TEMPLATE_PATH.exists():
        logger.error("Report template not found at %s", _TEMPLATE_PATH)
        return ""

    template_str = _TEMPLATE_PATH.read_text(encoding="utf-8")

    equity_curve = _build_equity_curve(trades, start_balance)
    session_data = _build_session_data(trades)
    regime_data = _build_regime_data(trades)
    dow_data = _build_dow_data(trades)
    heatmap_html = _build_heatmap_html(trades)

    context = {
        "date": date,
        "stats": stats,
        "trades": trades,
        "equity_curve": equity_curve,
        "session_data": session_data,
        "regime_data": regime_data,
        "dow_data": dow_data,
        "heatmap_html": heatmap_html,
    }

    rendered = _simple_render(template_str, context)

    output_path = _OUTPUT_DIR / f"report_{suffix}.html"
    output_path.write_text(rendered, encoding="utf-8")

    logger.info("Report generated: %s (%d trades)", output_path, len(trades))

    # Auto-open in browser
    try:
        webbrowser.open(f"file://{output_path.resolve()}")
    except Exception:
        pass

    return str(output_path)
