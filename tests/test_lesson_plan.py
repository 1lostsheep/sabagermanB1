from datetime import date, timedelta

from app import lesson_plan as lp

MON = date(2026, 11, 9)


def content():
    words = [{"id": f"w-s{i}", "topic": "school"} for i in range(7)]
    words += [{"id": f"w-d{i}", "topic": "doctor"} for i in range(3)]
    return {
        "topics": [{"id": "school"}, {"id": "doctor"}],
        "words": words,
        "listening": [{"id": "l-d", "topic": "doctor"}, {"id": "l-s", "topic": "school"}],
        "reading": [{"id": "r-s", "topic": "school"}],
        "letters": [{"id": "b-s", "topic": "school"}],
        "tasks": [{"id": "t-s", "topic": "school"}, {"id": "t-d", "topic": "doctor"}],
    }


def keys(plan):
    return [b["key"] for b in plan["blocks"]]


def test_weekday_has_two_sittings_and_max_5_words():
    p = lp.build_day_plan(MON, content(), set(), {}, due_count=3)
    assert p["kind"] == "lesson"
    nw = next(b for b in p["blocks"] if b["key"] == "new_words")
    assert len(nw["word_ids"]) == 5 and nw["topic"] == "school"
    assert {b["sitting"] for b in p["blocks"]} == {1, 2}
    assert keys(p)[:4] == ["review", "new_words", "spell", "listening"]
    assert next(b for b in p["blocks"] if b["key"] == "speaking")["coming_soon"]


def test_topic_items_preferred():
    p = lp.build_day_plan(MON, content(), set(), {}, due_count=0)
    listening = next(b for b in p["blocks"] if b["key"] == "listening")
    assert listening["item_id"] == "l-s"
    assert "review" not in keys(p)  # nothing due yet on day 1


def test_words_never_mix_topics():
    c = content()
    introduced = {f"w-s{i}" for i in range(5)}
    p = lp.build_day_plan(MON, c, introduced, {}, 0)
    assert next(b for b in p["blocks"] if b["key"] == "new_words")["word_ids"] == ["w-s5", "w-s6"]


def test_writing_and_reading_alternate_on_weekdays():
    kinds = []
    d = MON
    while len(kinds) < 6:
        if d.weekday() < 5:
            p = lp.build_day_plan(d, content(), set(), {}, 0)
            kinds.append("writing" if "writing" in keys(p) else "reading")
        d += timedelta(days=1)
    assert all(a != b for a, b in zip(kinds, kinds[1:]))  # includes Fri -> Mon


def test_saturday_is_mini_test_and_sunday_rest():
    sat, sun = MON + timedelta(days=5), MON + timedelta(days=6)
    p = lp.build_day_plan(sat, content(), set(), {}, 2, week_words=["w-s0", "w-s1"])
    assert p["kind"] == "weekly_test" and keys(p) == ["review", "weekly_test", "spell", "writing"]
    p = lp.build_day_plan(sun, content(), set(), {}, 2)
    assert p["kind"] == "rest" and p["blocks"][0]["optional"]
    assert lp.build_day_plan(sun, content(), set(), {}, 0)["blocks"] == []


def test_pick_item_repeats_oldest_when_all_used():
    items = [{"id": "a"}, {"id": "b"}]
    assert lp.pick_item(items, {"a": "2026-11-02", "b": "2026-11-01"}) == "b"
    assert lp.pick_item(items, {"a": "2026-11-02"}) == "b"
    assert lp.pick_item([], {}) is None


def test_no_new_words_left():
    c = content()
    p = lp.build_day_plan(MON, c, {w["id"] for w in c["words"]}, {}, 5)
    assert "new_words" not in keys(p)


def test_words_of_last_week():
    intro = {"a": MON - timedelta(days=7), "b": MON - timedelta(days=6), "c": MON - timedelta(days=1), "d": MON}
    assert lp.words_of_last_week(intro, MON) == ["b", "c"]


def test_perfect_days_in_a_row():
    d = [MON + timedelta(days=i) for i in range(5)]
    rows = [(d[0], "review", 3, 5),                       # not perfect
            (d[1], "review", 5, 5), (d[1], "new_words", 6, 6),
            (d[2], "review", 4, 4), (d[2], "listening", 1, 2),   # listening doesn't count
            (d[3], "new_words", 6, 6), (d[3], "speaking", None, None)]
    assert lp.perfect_days_in_a_row(rows) == 3
    rows.append((d[4], "weekly_test", 9, 10))
    assert lp.perfect_days_in_a_row(rows) == 0
    assert lp.perfect_days_in_a_row([]) == 0


def test_bonus_words_skip_todays_planned_words():
    c = content()
    planned = ["w-s0", "w-s1", "w-s2", "w-s3", "w-s4"]
    assert lp.bonus_words(c, set(), reserved=planned) == ["w-s5", "w-s6"]
    assert lp.bonus_words(c, {f"w-s{i}" for i in range(7)}) == ["w-d0", "w-d1", "w-d2"]


def test_saturday_test_uses_fresh_test_items_and_weekdays_never_do():
    c = content()
    c["listening"] += [{"id": "l-t-a2", "topic": "school", "level": "A2", "test": True},
                       {"id": "l-t-b1", "topic": "school", "level": "B1", "test": True}]
    c["reading"] += [{"id": "r-t-a2", "topic": "school", "level": "A2", "test": True}]
    sat = MON + timedelta(days=5)
    p = lp.build_day_plan(sat, c, set(), {}, 0, week_words=["w-s0"])
    assert keys(p) == ["weekly_test", "test_listening_a2", "test_listening_b1", "test_reading_a2", "spell", "writing"]
    for d in range(5):  # weekdays: never a test item
        wk = lp.build_day_plan(MON + timedelta(days=d), c, set(), {"l-s": "x", "l-d": "x"}, 0)
        assert all(b.get("item_id") not in ("l-t-a2", "l-t-b1", "r-t-a2") for b in wk["blocks"])


def test_level_check_saturday():
    p = lp.build_day_plan(MON + timedelta(days=5), content(), set(), {}, 3, level_check_due=True)
    assert p["kind"] == "level_check" and keys(p) == ["level_check"]


def week(day, words, lis, rea, wri, lis_b1=0.0):
    rows = [(day, "weekly_test", None, words * 10, 10), (day, "writing", "b-x", wri * 4, 4),
            (day, "test_listening_a2", "l-a", lis * 2, 2), (day, "test_reading_a2", "r-a", rea * 2, 2),
            (day, "test_listening_b1", "l-b", lis_b1 * 2, 2)]
    return rows


def test_weekly_results_and_readiness():
    items = {"l-a": {"level": "A2"}, "r-a": {"level": "A2"}, "l-b": {"level": "B1"}}
    s1, s2, s3 = "2026-11-28", "2026-12-05", "2026-12-12"
    rows = week(s1, 0.9, 1.0, 1.0, 1.0) + week(s2, 0.7, 1.0, 1.0, 1.0)
    w = lp.weekly_results(rows, items)
    assert [x["passed"] for x in w] == [True, False] and w[1]["missing"] == ["words"]
    assert w[0]["listening_b1"] == 0.0
    due, _ = lp.level_check_due(w, None, date(2026, 12, 6))
    assert not due
    rows += week(s3, 0.9, 1.0, 0.5 + 0.5, 1.0)
    w = lp.weekly_results(rows, items)
    due, _ = lp.level_check_due(w[1:], None, date(2026, 12, 13))      # s2 failed, s3 passed: not yet
    assert not due
    due, why = lp.level_check_due([w[0], w[2]], None, date(2026, 12, 13))
    assert due and "two" in why


def test_level_check_after_eight_weeks_anyway():
    due, why = lp.level_check_due([], date(2026, 11, 16), date(2027, 1, 11))
    assert due and "8 weeks" in why
    assert not lp.level_check_due([], date(2026, 11, 16), date(2027, 1, 4))[0]


def test_week_without_word_test_is_judged_on_what_was_tested():
    rows = [("2026-11-28", "test_listening_a2", "l-a", 2, 2), ("2026-11-28", "test_reading_a2", "r-a", 2, 2),
            ("2026-11-28", "writing", "b-x", 4, 4)]
    w = lp.weekly_results(rows, {"l-a": {"level": "A2"}, "r-a": {"level": "A2"}})
    assert w[0]["passed"] and w[0]["missing"] == []
    only_words = lp.weekly_results([("2026-11-28", "weekly_test", None, 10, 10)], {})
    assert not only_words[0]["passed"]          # listening/reading must be part of it


def test_she_writes_words_every_day_and_sometimes_a_sentence():
    c = content()
    for i, w in enumerate(c["words"]):
        w["example"] = {"de": f"Satz {i}.", "en": "x"}
    sentence_days = 0
    for d in range(6):  # Mon..Sat
        p = lp.build_day_plan(MON + timedelta(days=d), c, {"w-s0", "w-s1"}, {}, 0, week_words=["w-s0", "w-s1"])
        sp = next(b for b in p["blocks"] if b["key"] == "spell")
        assert 1 <= len(sp["word_ids"]) <= lp.SPELL_WORDS
        if "sentence_word" in sp:
            sentence_days += 1
            assert sp["sentence_word"] in sp["word_ids"]
            assert "writing" not in keys(p)  # the sentence comes on days without a letter
    assert 2 <= sentence_days <= 3


def test_spell_uses_met_words_when_no_new_words():
    c = content()
    every = {w["id"] for w in c["words"]}
    p = lp.build_day_plan(MON, c, every, {}, 0)
    sp = next(b for b in p["blocks"] if b["key"] == "spell")
    assert len(sp["word_ids"]) == lp.SPELL_WORDS and set(sp["word_ids"]) <= every
