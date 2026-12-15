"""Messages read the way people say them: the arrival time in each language's own words."""
from datetime import datetime

from app.services import notify


def test_arrival_time_is_said_the_way_each_language_says_it():
    at = datetime(2026, 12, 13, 6, 10)            # 11:40 in the morning, India time
    assert "arrives around 11:40 AM." in notify.render("out", "en", {"eta": at, "code": "2546"})
    assert "ಸುಮಾರು ಬೆಳಿಗ್ಗೆ 11:40 ಕ್ಕೆ" in notify.render("out", "kn", {"eta": at, "code": "2546"})
    assert "लगभग सुबह 11:40 बजे" in notify.render("out", "hi", {"eta": at, "code": "2546"})
    late = datetime(2026, 12, 13, 19, 47)         # 1:17 at night
    assert "ರಾತ್ರಿ 1:17" in notify.render("say_out", "kn", {"eta": late, "code_spoken": "2 5 4 6"})
    assert "दोपहर 2:05" in notify.render("say_out", "hi", {"eta": datetime(2026, 12, 13, 8, 35), "code_spoken": "1"})
    assert "AM" not in notify.render("out", "kn", {"eta": at, "code": "2546"})
