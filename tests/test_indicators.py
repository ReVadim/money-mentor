from app.indicators import forecast_color, state_for


def test_state_green_when_covered():
    state = state_for(50000, 43200)
    assert state["kind"] == "ok"
    assert state["frame"] == "frame-ok"
    assert state["pct"] == 0


def test_state_no_payments():
    state = state_for(100, None)
    assert state["kind"] == "ok"
    assert state["frame"] == "frame-ok"


def test_state_gradient():
    state = state_for(800, 1000)
    assert state["pct"] == 20
    assert state["kind"] == "warn"
    assert state["frame"] == "frame-ok"
    hue = int(state["color"].split("(")[1].split(",")[0])
    assert hue == 114

    state = state_for(500, 1000)
    assert state["pct"] == 50
    assert state["frame"] == "frame-warn"
    hue = int(state["color"].split("(")[1].split(",")[0])
    assert hue == 71

    state = state_for(0, 1000)
    assert state["pct"] == 100
    assert state["frame"] == "frame-bad"
    hue = int(state["color"].split("(")[1].split(",")[0])
    assert hue == 0


def test_state_debt():
    state = state_for(-1500, 43200)
    assert state["kind"] == "debt"
    assert state["frame"] == "frame-debt"
    assert state["color"].startswith("hsl(0")


def test_forecast_color_covered_is_green():
    assert forecast_color(5000, 1000) == "hsl(142, 60%, 52%)"


def test_forecast_color_exact_cover_is_green():
    assert forecast_color(1000, 1000) == "hsl(142, 60%, 52%)"


def test_forecast_color_small_deficit_yellow():
    assert forecast_color(900, 1000) == "hsl(43, 68%, 52%)"


def test_forecast_color_half_deficit_orange():
    assert forecast_color(500, 1000) == "hsl(24, 68%, 52%)"


def test_forecast_color_full_deficit_red():
    assert forecast_color(0, 1000) == "hsl(0, 68%, 52%)"


def test_forecast_color_deep_debt_darker_red():
    assert forecast_color(-500, 1000) == "hsl(0, 72%, 47%)"
    assert forecast_color(-1000, 1000) == "hsl(0, 72%, 42%)"


def test_forecast_color_no_light_green_zone():
    from app.indicators import GREEN_HUE

    for covered in range(0, 999, 100):
        color = forecast_color(covered, 1000)
        assert color != f"hsl({GREEN_HUE}, 68%, 52%)"


def test_forecast_color_stays_red_after_debt_even_if_income_covers():
    assert forecast_color(-62700, 15600) == "hsl(0, 72%, 42%)"


def test_forecast_color_negative_projected_always_red():
    for projected in (-1, -100, -50000):
        assert forecast_color(projected, 1000).startswith("hsl(0, 72%,")


def test_forecast_color_recovers_to_green_after_income():
    assert forecast_color(22300, 15600) == "hsl(142, 60%, 52%)"
    assert forecast_color(130300, 8000) == "hsl(142, 60%, 52%)"


def test_forecast_color_after_debt_still_red_when_projected_negative():
    assert forecast_color(-300, 1100) == "hsl(0, 72%, 49%)"
    assert forecast_color(-17700, 2500) == "hsl(0, 72%, 42%)"
