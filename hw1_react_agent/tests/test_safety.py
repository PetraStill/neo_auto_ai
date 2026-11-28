"""Unit-тести для safety.py."""

from safety import LoopDetector, StopController


def test_loop_detector_detects_repeat():
    detector = LoopDetector(max_repeats=3)
    assert detector.check("get_weather", {"city": "Kyiv"}) is False
    assert detector.check("get_weather", {"city": "Kyiv"}) is False
    assert detector.check("get_weather", {"city": "Kyiv"}) is True


def test_loop_detector_not_triggered_for_different_args():
    detector = LoopDetector(max_repeats=3)
    assert detector.check("get_weather", {"city": "Kyiv"}) is False
    assert detector.check("get_weather", {"city": "Lviv"}) is False
    assert detector.check("get_weather", {"city": "Kyiv"}) is False


def test_stop_controller_max_steps():
    controller = StopController(max_steps=2, timeout_seconds=100)
    should_stop, reason = controller.should_stop(step_count=2)
    assert should_stop is True
    assert "ліміт кроків" in reason


def test_stop_controller_timeout():
    controller = StopController(max_steps=10, timeout_seconds=0.1)
    controller.reset()
    should_stop, reason = controller.should_stop(step_count=1, now=controller._start_time + 0.2)
    assert should_stop is True
    assert "Таймаут" in reason


def test_stop_controller_loop_detection():
    controller = StopController(max_steps=10, timeout_seconds=100, max_repeats=3)
    repeated = {"name": "get_weather", "args": {"city": "Kyiv", "days": 1}}
    assert controller.should_stop(step_count=1, tool_calls=[repeated])[0] is False
    assert controller.should_stop(step_count=2, tool_calls=[repeated])[0] is False
    should_stop, reason = controller.should_stop(step_count=3, tool_calls=[repeated])
    assert should_stop is True
    assert "зациклення" in reason.lower()
