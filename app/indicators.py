GREEN_HUE = 142


def forecast_color(projected: int, amount: int, debt_mode: bool = False) -> str:
    if not debt_mode and projected >= 0 and projected >= amount:
        return f"hsl({GREEN_HUE}, 60%, 52%)"
    deficit = (amount - projected) * 100 / amount
    if not debt_mode and projected >= 0:
        hue = round(48 * (1 - min(deficit, 100) / 100))
        return f"hsl({hue}, 68%, 52%)"
    if projected >= 0:
        return "hsl(0, 72%, 52%)"
    light = max(42, round(52 - (min(deficit, 200) - 100) * 0.1))
    return f"hsl(0, 72%, {light}%)"


def state_for(balance_value: int, upcoming_total: int | None) -> dict:
    if balance_value < 0:
        return {"kind": "debt", "frame": "frame-debt", "color": "hsl(0, 78%, 62%)", "pct": 100}
    if upcoming_total is None or balance_value >= upcoming_total:
        return {
            "kind": "ok",
            "frame": "frame-ok",
            "color": f"hsl({GREEN_HUE}, 60%, 52%)",
            "pct": 0,
        }
    pct = round((upcoming_total - balance_value) * 100 / upcoming_total)
    pct = max(1, min(100, pct))
    hue = round(GREEN_HUE - GREEN_HUE * pct / 100)
    frame = "frame-ok" if pct <= 20 else ("frame-warn" if pct <= 60 else "frame-bad")
    return {"kind": "warn", "frame": frame, "color": f"hsl({hue}, 68%, 52%)", "pct": pct}
