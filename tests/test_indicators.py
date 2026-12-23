from app.indicators import state_for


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
