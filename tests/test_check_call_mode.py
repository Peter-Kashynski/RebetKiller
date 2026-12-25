from src.vision.ocr import classify_middle_button, parse_action_bar_check_call


def test_parse_action_bar_call_amount():
    mode, amt = parse_action_bar_check_call("FOLD CALL4 33928 5012")
    assert mode == "call"
    assert amt == 4.0


def test_classify_middle_call_compact():
    mode, amt = classify_middle_button("CALL6")
    assert mode == "call"
    assert amt == 6.0


def test_action_bar_check_when_no_raise():
    mode, _ = parse_action_bar_check_call("FOLD CHECK BET")
    assert mode == "check"