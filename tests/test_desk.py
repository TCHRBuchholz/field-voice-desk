from field_voice.desk import FieldDesk
from field_voice.weather import WeatherClient


def _desk() -> FieldDesk:
    def fetch(url: str) -> dict:
        if url.endswith("43.31858,-89.07277") or "/points/" in url:
            return {"properties": {"forecast": "https://api.weather.gov/grid/forecast"}}
        return {
            "properties": {
                "periods": [
                    {
                        "name": "This afternoon",
                        "shortForecast": "Sunny",
                        "temperature": 72,
                        "temperatureUnit": "F",
                    }
                ]
            }
        }

    return FieldDesk(weather=WeatherClient(fetch=fetch))


def test_note_reads_lot_back_and_includes_weather():
    desk = _desk()
    reply = desk.turn("CA1", "North demo, standing water on the path")
    assert reply.end_session is False
    assert "North demo" in reply.text
    assert "standing water on the path" in reply.text
    assert "I wrote that note" in reply.text
    assert "Sunny" in reply.text
    assert "72" in reply.text
    note = desk.notes.latest("CA1")
    assert note is not None
    assert note.lot_spoken == "North demo"
    assert note.observation == "standing water on the path"


def test_missing_lot_asks_and_does_not_save():
    desk = _desk()
    reply = desk.turn("CA2", "standing water")
    assert "Which demo lot" in reply.text
    assert desk.notes.latest("CA2") is None


def test_lot_without_observation_asks_what_was_seen():
    desk = _desk()
    reply = desk.turn("CA3", "South demo")
    assert "South demo" in reply.text
    assert "What did you see" in reply.text
    assert desk.notes.latest("CA3") is None


def test_pending_lot_takes_the_next_observation():
    desk = _desk()
    desk.turn("CA4", "East demo")
    reply = desk.turn("CA4", "I saw a fallen branch")
    assert "fallen branch" in reply.text
    note = desk.notes.latest("CA4")
    assert note is not None
    assert note.lot_key == "east-demo"


def test_read_back_and_goodbye():
    desk = _desk()
    desk.turn("CA5", "North demo, standing water on the path")
    read = desk.turn("CA5", "Read that note back")
    assert "standing water on the path" in read.text
    done = desk.turn("CA5", "Goodbye")
    assert done.end_session is True
    assert "saved" in done.text


def test_weather_failure_still_saves_the_note():
    def fetch(url: str) -> dict:
        raise OSError("offline")

    desk = FieldDesk(weather=WeatherClient(fetch=fetch))
    reply = desk.turn("CA6", "North demo, mud at the gate")
    assert "mud at the gate" in reply.text
    assert "could not read the field weather" in reply.text
    assert desk.notes.latest("CA6") is not None
