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


def test_north_field_alias_saves_the_note():
    desk = _desk()
    reply = desk.turn("CA7", "The north field has standing water on the path")
    assert "North demo" in reply.text
    note = desk.notes.latest("CA7")
    assert note is not None
    assert note.lot_key == "north-demo"
    assert note.observation == "standing water on the path"


def test_not_north_keeps_the_south_lot():
    desk = _desk()
    reply = desk.turn("CA8", "Not the north demo. South demo, standing water")
    note = desk.notes.latest("CA8")
    assert note is not None
    assert note.lot_key == "south-demo"
    assert "standing water" in note.observation
    assert "north" not in note.observation
    assert "North demo" not in reply.text
    assert "South demo" in reply.text


def test_later_lot_wins_a_mind_change():
    desk = _desk()
    reply = desk.turn("CA9", "South demo, wait, north demo, a fallen branch")
    note = desk.notes.latest("CA9")
    assert note is not None
    assert note.lot_key == "north-demo"
    assert "fallen branch" in note.observation
    assert "South demo" not in reply.text


def test_read_word_inside_a_new_note_saves_it():
    desk = _desk()
    reply = desk.turn("CA10", "I read standing water on the north demo")
    note = desk.notes.latest("CA10")
    assert note is not None
    assert "standing water" in note.observation
    assert "I wrote that note" in reply.text


def test_follow_up_without_a_lot_uses_the_last_lot():
    desk = _desk()
    desk.turn("CA11", "North demo, standing water on the path")
    reply = desk.turn("CA11", "Also a fallen branch")
    note = desk.notes.latest("CA11")
    assert note is not None
    assert note.lot_key == "north-demo"
    assert note.observation == "a fallen branch"
    assert "fallen branch" in reply.text


def test_goodbye_with_a_new_observation_saves_then_ends():
    desk = _desk()
    reply = desk.turn("CA12", "North demo, standing water. Goodbye.")
    assert reply.end_session is True
    note = desk.notes.latest("CA12")
    assert note is not None
    assert note.observation == "standing water"
    assert "Goodbye" in reply.text


def test_temperature_stays_inside_a_real_observation():
    desk = _desk()
    desk.turn("CA13", "North demo, standing water and the temperature is dropping")
    note = desk.notes.latest("CA13")
    assert note is not None
    assert "standing water" in note.observation
    assert "temperature" in note.observation


def test_weather_request_does_not_save_a_note():
    desk = _desk()
    reply = desk.turn("CA14", "What's the weather on the north demo")
    assert desk.notes.latest("CA14") is None
    assert "Field weather" in reply.text
    assert "Sunny" in reply.text


def test_not_far_from_the_lot_still_saves_the_sighting():
    desk = _desk()
    desk.turn("CA15", "I did not see standing water on the north demo")
    note = desk.notes.latest("CA15")
    assert note is not None
    assert note.lot_key == "north-demo"
    assert "not" in note.observation
    assert "standing water" in note.observation


def test_weather_failure_still_saves_the_note():
    def fetch(url: str) -> dict:
        raise OSError("offline")

    desk = FieldDesk(weather=WeatherClient(fetch=fetch))
    reply = desk.turn("CA6", "North demo, mud at the gate")
    assert "mud at the gate" in reply.text
    assert "could not read the field weather" in reply.text
    assert desk.notes.latest("CA6") is not None
