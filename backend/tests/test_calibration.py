from calibrate import best_threshold


def test_calibration_separates_present_and_absent_examples():
    threshold, accuracy = best_threshold([(0.8, True), (0.7, True), (0.2, False), (0.1, False)])
    assert 0.2 < threshold <= 0.7
    assert accuracy == 1.0
