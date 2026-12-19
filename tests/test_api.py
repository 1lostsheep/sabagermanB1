import pytest

from app import db, usage
from app.server import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("COACH_TODAY", "2026-11-09")  # a Monday
    monkeypatch.setenv("PAZ_PIN", "4321")
    monkeypatch.setattr("app.server.DATA", tmp_path)
    app = create_app(db_path=tmp_path / "t.db")
    app.config["TESTING"] = True
    return app.test_client()


def finish_placement(c):
    t = c.get("/api/placement").get_json()
    words = next(s for s in t["test"]["sections"] if s["id"] == "words")
    for it in words["items"]:
        c.post("/api/placement/answer", json={"item_id": it["id"], "section": "words", "level": it["level"],
                                              "answer": it["answer"], "correct": True})
    note = "Liebe Frau Becker, meine Tochter ist krank. Sie hat Fieber. Sie kommt morgen wieder. Viele Grüße"
    return c.post("/api/placement/finish", json={"ratings": [{"level": "A2", "value": 2}], "note": note}).get_json()


def test_placement_then_lessons(client):
    assert client.get("/api/state").get_json()["placement"] == "none"
    res = finish_placement(client)
    assert res["levels"]["vocabulary"] == "b1"
    assert res["levels"]["writing"] == "a2"
    assert res["levels"]["speaking"] == "a2"
    s = client.get("/api/state").get_json()
    assert s["placement"] == "done" and s["plan_kind"] == "lesson"


def test_day_plan_and_block_done(client, monkeypatch):
    finish_placement(client)
    today = client.get("/api/today").get_json()
    nw = next(b for b in today["blocks"] if b["type"] == "new_words")
    assert len(nw["words"]) == 5 and nw["topic"] == "school"
    assert all(len(w["distractors"]) == 2 for w in nw["words"])
    lst = next(b for b in today["blocks"] if b["type"] == "listening")
    assert lst["item"]["audio"].endswith(".ogg")
    r = client.post("/api/block/done", json={"key": "listening", "seconds": 700, "score": 1, "max": 2,
                                            "content_id": lst["item_id"]}).get_json()
    assert r["sittings"]["1"]["done"] == 1
    assert r["streak"] == 1  # 10+ minutes counts
    assert client.post("/api/block/done", json={"key": "nope"}).status_code == 400


def test_flashcards_mistakes_first_next_day(client, monkeypatch):
    finish_placement(client)
    today = client.get("/api/today").get_json()
    ids = next(b for b in today["blocks"] if b["type"] == "new_words")["word_ids"]
    client.post("/api/words/learned", json={"word_ids": ids})
    assert client.get("/api/review").get_json()["cards"] == []  # first review is tomorrow

    monkeypatch.setenv("COACH_TODAY", "2026-11-10")
    q = [c["id"] for c in client.get("/api/review").get_json()["cards"]]
    assert sorted(q) == sorted(ids)
    wrong = q[-1]
    for wid in q:
        client.post("/api/review", json={"word_id": wid, "correct": wid != wrong})

    monkeypatch.setenv("COACH_TODAY", "2026-11-11")
    q = [c["id"] for c in client.get("/api/review").get_json()["cards"]]
    assert q == [wrong]  # only the mistake is due, the others wait 2 days

    monkeypatch.setenv("COACH_TODAY", "2026-11-12")
    q = [c["id"] for c in client.get("/api/review").get_json()["cards"]]
    assert q[0] == wrong or wrong not in q  # mistake first (if still due)


def test_next_day_gets_next_words(client, monkeypatch):
    finish_placement(client)
    ids = next(b for b in client.get("/api/today").get_json()["blocks"] if b["type"] == "new_words")["word_ids"]
    client.post("/api/words/learned", json={"word_ids": ids})
    monkeypatch.setenv("COACH_TODAY", "2026-11-10")
    ids2 = next(b for b in client.get("/api/today").get_json()["blocks"] if b["type"] == "new_words")["word_ids"]
    assert not set(ids) & set(ids2)


def test_sunday_rest(client, monkeypatch):
    finish_placement(client)
    monkeypatch.setenv("COACH_TODAY", "2026-11-15")
    assert client.get("/api/state").get_json()["plan_kind"] == "rest"


def test_paz_page_needs_pin(client):
    finish_placement(client)
    assert client.get("/api/paz/summary").status_code == 401
    assert client.post("/api/paz/login", json={"pin": "0000"}).status_code == 401
    assert client.post("/api/paz/login", json={"pin": "4321"}).status_code == 200
    d = client.get("/api/paz/summary").get_json()
    assert d["placement"]["auto"]["writing"] == "a2"
    client.post("/api/paz/override", json={"area": "writing", "level": "b1"})
    d = client.get("/api/paz/summary").get_json()
    assert d["placement"]["levels"]["writing"] == "b1"


def test_hint_flag_shows_on_paz_page(client):
    client.post("/api/hint-flag", json={"item_id": "w-schule", "hint_text": "ትምህርት ቤት"})
    client.post("/api/paz/login", json={"pin": "4321"})
    flags = client.get("/api/paz/summary").get_json()["hint_flags"]
    assert flags[0]["item_id"] == "w-schule"


def test_usage_counter(tmp_path):
    conn = db.connect(tmp_path / "u.db")
    db.init(conn)
    from datetime import date
    d = date(2026, 11, 9)
    usage.record(conn, 1000, 500, d)
    usage.record(conn, 1000, 500, d)
    m = usage.this_month(conn, d)
    assert m["calls"] == 2 and m["input_tokens"] == 2000
    assert usage.can_spend(conn, 25, d)
    assert not usage.can_spend(conn, 0.001, d)
    assert usage.this_month(conn, date(2026, 12, 1))["calls"] == 0


def test_pin_ignores_spaces(client):
    assert client.post("/api/paz/login", json={"pin": " 4321 "}).status_code == 200


def test_picture_flag_shows_on_paz_page_until_replaced(client):
    finish_placement(client)
    w = next(b for b in client.get("/api/today").get_json()["blocks"] if b["type"] == "new_words")["words"][0]
    assert client.post("/api/picture-flag", json={"item_id": w["id"], "label": w["de"], "picture": w["picture"]}).status_code == 200
    client.post("/api/picture-flag", json={"item_id": w["id"], "label": w["de"], "picture": w["picture"]})
    # a picture that is no longer used in the content does not show
    client.post("/api/picture-flag", json={"item_id": "w-old", "label": "alt", "picture": "/media/pictures/arasaac/1.png"})
    assert client.post("/api/picture-flag", json={"picture": "/etc/passwd"}).status_code == 400
    client.post("/api/paz/login", json={"pin": "4321"})
    flags = client.get("/api/paz/summary").get_json()["picture_flags"]
    assert len(flags) == 1 and flags[0]["item_id"] == w["id"] and flags[0]["n"] == 2


def test_daily_goal_and_extra_practice_time(client):
    finish_placement(client)
    s = client.get("/api/state").get_json()
    assert s["goal_minutes"] == 30 and s["minutes_today"] == 0
    r = client.post("/api/time", json={"seconds": 600}).get_json()
    assert r["minutes_today"] == 10
    assert client.post("/api/paz/goal", json={"minutes": 45}).status_code == 401
    client.post("/api/paz/login", json={"pin": "4321"})
    assert client.post("/api/paz/goal", json={"minutes": 2}).status_code == 400
    assert client.post("/api/paz/goal", json={"minutes": 45}).get_json()["goal_minutes"] == 45
    assert client.get("/api/state").get_json()["goal_minutes"] == 45


def test_goal_rises_5_minutes_each_week_up_to_75(client, monkeypatch):
    assert client.get("/api/state").get_json()["goal_minutes"] == 30       # Mon 9 Nov: week 1
    monkeypatch.setenv("COACH_TODAY", "2026-11-15")                          # Sunday, same week
    assert client.get("/api/state").get_json()["goal_minutes"] == 30
    monkeypatch.setenv("COACH_TODAY", "2026-11-16")                          # next Monday
    assert client.get("/api/state").get_json()["goal_minutes"] == 35
    monkeypatch.setenv("COACH_TODAY", "2026-12-21")                          # 6 weeks later
    assert client.get("/api/state").get_json()["goal_minutes"] == 60
    monkeypatch.setenv("COACH_TODAY", "2027-03-01")
    assert client.get("/api/state").get_json()["goal_minutes"] == 75        # capped


def test_bonus_words_after_three_perfect_days(client, monkeypatch):
    finish_placement(client)
    assert client.get("/api/bonus").get_json()["bonus_ready"] is False
    for d in ("2026-11-09", "2026-11-10", "2026-11-11"):
        monkeypatch.setenv("COACH_TODAY", d)
        today = client.get("/api/today").get_json()
        nw = next(b for b in today["blocks"] if b["type"] == "new_words")
        client.post("/api/words/learned", json={"word_ids": nw["word_ids"]})
        client.post("/api/block/done", json={"key": "new_words", "score": 6, "max": 6})
    b = client.get("/api/bonus").get_json()
    assert b["perfect_days"] == 3 and b["bonus_ready"] is True and len(b["words"]) == 5
    # bonus words are not the ones already learned, nor tomorrow's... they are new
    client.post("/api/words/learned", json={"word_ids": [w["id"] for w in b["words"]]})
    client.post("/api/bonus/done")
    assert client.get("/api/bonus").get_json()["bonus_ready"] is False      # once a day
    assert client.get("/api/state").get_json()["bonus_ready"] is False
    # a day with a mistake resets the run
    monkeypatch.setenv("COACH_TODAY", "2026-11-12")
    client.post("/api/block/done", json={"key": "new_words", "score": 4, "max": 6})
    assert client.get("/api/bonus").get_json()["perfect_days"] == 0


def test_weekly_tests_decide_the_level_test(client, monkeypatch):
    finish_placement(client)                                   # placement on Mon 9 Nov
    for sat in ("2026-11-14", "2026-11-21"):                   # two Saturday tests, both passed
        monkeypatch.setenv("COACH_TODAY", sat)
        plan = client.get("/api/today").get_json()
        for b in plan["blocks"]:
            client.post("/api/block/done", json={"key": b["key"], "score": 10, "max": 10,
                                                "content_id": b.get("item_id")})
    monkeypatch.setenv("COACH_TODAY", "2026-11-21")
    client.post("/api/paz/login", json={"pin": "4321"})
    r = client.get("/api/paz/summary").get_json()["readiness"]
    assert r["due"] and len(r["weeks"]) == 2 and all(w["passed"] for w in r["weeks"])
    monkeypatch.setenv("COACH_TODAY", "2026-11-28")            # next Saturday: level test
    assert client.get("/api/state").get_json()["plan_kind"] == "level_check"
    t = client.get("/api/placement?kind=levelcheck").get_json()
    assert t["test"]["id"] == "levelcheck-1"
    client.post("/api/placement/answer?kind=levelcheck", json={"item_id": "lc1-w01", "section": "words",
                                                               "level": "A1", "answer": 0, "correct": True})
    res = client.post("/api/placement/finish?kind=levelcheck", json={"ratings": [], "note": "", "seconds": 1800}).get_json()
    assert res["ok"]
    s = client.get("/api/state").get_json()
    assert s["level_test"] is None and s["minutes_today"] == 30
    d = client.get("/api/paz/summary").get_json()
    assert [x["kind"] for x in d["level_history"]] == ["placement", "levelcheck"]
    assert d["readiness"]["due"] is False and d["readiness"]["weeks"] == []   # counting starts again


def test_paz_word_list(client, monkeypatch):
    finish_placement(client)
    ids = next(b for b in client.get("/api/today").get_json()["blocks"] if b["type"] == "new_words")["word_ids"]
    client.post("/api/words/learned", json={"word_ids": ids})
    assert client.get("/api/paz/words").status_code == 401
    client.post("/api/paz/login", json={"pin": "4321"})
    words = client.get("/api/paz/words").get_json()["words"]
    by = {w["id"]: w for w in words}
    assert all(by[i]["status"] == "learning" for i in ids)
    assert sum(1 for w in words if w["status"] == "new") == len(words) - len(ids)
    assert by[ids[0]]["en"] and by[ids[0]]["picture"].startswith("/media/pictures/")


def test_she_writes_words_every_day(client, monkeypatch):
    finish_placement(client)
    sp = next(b for b in client.get("/api/today").get_json()["blocks"] if b["type"] == "spell")
    assert len(sp["words"]) == 3 and all(w["de"] and w["audio"] for w in sp["words"])
    assert sp["sitting"] == 1
    # on a day without a letter she also writes one whole sentence
    monkeypatch.setenv("COACH_TODAY", "2026-11-10")
    t = client.get("/api/today").get_json()
    if not any(b["type"] == "writing" for b in t["blocks"]):
        sp = next(b for b in t["blocks"] if b["type"] == "spell")
        assert sp["sentence"]["de"] and sp["sentence"]["audio"].endswith(".ogg")
    # extra practice: 2 words to write
    client.post("/api/words/learned", json={"word_ids": ["w-schule", "w-kind"]})
    assert len(client.get("/api/practice").get_json()["spell"]["words"]) == 2
