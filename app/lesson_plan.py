"""Builds the day's lesson from prepared content.

Mon-Fri (2 sittings, about 75 min):
  sitting 1: review (10) · new words (10) · write the words (5) · listening (10)
  sitting 2: speaking (15, coming soon) · writing OR reading (20, alternating days) · real-life task (5)
Saturday: review + mini-test of the week's words + write the words + one letter
"Write the words": she types 3 words; on reading days (no letter) also one whole sentence.
Sunday:   rest day (review is optional)

The plan is built once per day and stored, so it stays the same all day.
"""
import random
from datetime import date, timedelta

NEW_WORDS_PER_DAY = 5
SATURDAY, SUNDAY = 5, 6
WEEKLY_TEST_MAX_WORDS = 15
SPELL_WORDS = 3


def _block(key, kind, sitting, minutes, **extra):
    return {"key": key, "type": kind, "sitting": sitting, "minutes": minutes, **extra}


def topic_order(content) -> list[str]:
    return [t["id"] for t in content.get("topics", [])]


def next_new_words(content, introduced: set, limit: int = NEW_WORDS_PER_DAY) -> list[str]:
    """Next words not yet learned, in topic order, never mixing two topics in one day."""
    order = {t: i for i, t in enumerate(topic_order(content))}
    words = [w for w in content.get("words", []) if w["id"] not in introduced]
    words.sort(key=lambda w: order.get(w["topic"], len(order)))  # stable: keeps file order
    if not words:
        return []
    topic = words[0]["topic"]
    return [w["id"] for w in words if w["topic"] == topic][:limit]


def lesson_items(items):
    """Items for normal lessons (test items are kept for the Saturday test)."""
    return [i for i in items if not i.get("test")]


def test_items(items, level=None):
    return [i for i in items if i.get("test") and (level is None or i.get("level") == level)]


def pick_item(items, used: dict, topic: str | None = None) -> str | None:
    """Next unused item, preferring today's topic. When all are used, repeat the oldest one."""
    if not items:
        return None
    unused = [i for i in items if i["id"] not in used]
    if unused:
        same = [i for i in unused if i.get("topic") == topic]
        return (same or unused)[0]["id"]
    return min(items, key=lambda i: (used[i["id"]], i["id"]))["id"]


def spell_block(day: date, content, word_ids, introduced, sentence: bool, sitting: int = 1):
    """She types words herself (and sometimes a whole sentence). Today's words first, else words she has met."""
    by_id = {w["id"]: w for w in content.get("words", [])}
    ids = [w for w in word_ids if w in by_id][:SPELL_WORDS]
    if len(ids) < SPELL_WORDS:
        met = sorted(w for w in introduced if w in by_id and w not in ids)
        random.Random(day.toordinal()).shuffle(met)
        ids += met[: SPELL_WORDS - len(ids)]
    if not ids:
        return None
    extra = {"word_ids": ids}
    if sentence:
        with_ex = [w for w in ids if (by_id[w].get("example") or {}).get("de")]
        if with_ex:
            extra["sentence_word"] = with_ex[0]
    return _block("spell", "spell", sitting, 5, **extra)


def writing_day(day: date) -> bool:
    """Writing and reading alternate. Fri->Mon is 3 days, so weekdays always alternate."""
    return day.toordinal() % 2 == 0


def build_day_plan(day: date, content, introduced: set, used: dict, due_count: int,
                   week_words=(), level_check_due: bool = False) -> dict:
    """
    introduced: word ids Saba has already learned
    used:       {content_id: 'YYYY-MM-DD' last used}
    due_count:  number of flashcards due for review today
    week_words: word ids introduced in the last 7 days (for Saturday's test)
    level_check_due: the weekly tests say she is ready (or 8 weeks passed): Saturday is a level test
    """
    wd = day.weekday()
    review = _block("review", "review", 1, 10)

    if wd == SUNDAY:
        blocks = [dict(review, optional=True)] if due_count else []
        return {"day": day.isoformat(), "kind": "rest", "blocks": blocks}

    if wd == SATURDAY:
        if level_check_due:
            return {"day": day.isoformat(), "kind": "level_check",
                    "blocks": [_block("level_check", "level_check", 1, 45)]}
        blocks = []
        if due_count:
            blocks.append(review)
        if week_words:
            blocks.append(_block("weekly_test", "weekly_test", 1, 10,
                                 word_ids=list(week_words)[:WEEKLY_TEST_MAX_WORDS]))
        # fresh exam-style test items: one A2 and one B1 for listening and for reading
        for kind, area in (("listening", "listening"), ("reading", "reading")):
            for level in ("A2", "B1"):
                item = pick_item(test_items(content.get(kind, []), level), used)
                if item:
                    blocks.append(_block(f"test_{area}_{level.lower()}", kind, 1, 5, item_id=item, test=True))
        spell = spell_block(day, content, list(week_words)[-SPELL_WORDS:], introduced, sentence=False)
        if spell:
            blocks.append(spell)
        letter = pick_item(lesson_items(content.get("letters", [])), used)
        if letter:
            blocks.append(_block("writing", "writing", 1, 10, item_id=letter))
        return {"day": day.isoformat(), "kind": "weekly_test", "blocks": blocks}

    blocks = []
    if due_count:
        blocks.append(review)
    new = next_new_words(content, introduced)
    topic = None
    if new:
        topic = next(w["topic"] for w in content["words"] if w["id"] == new[0])
        blocks.append(_block("new_words", "new_words", 1, 10, word_ids=new, topic=topic))
    # every day she writes words herself; on days without a letter also one whole sentence
    spell = spell_block(day, content, new, introduced, sentence=not writing_day(day))
    if spell:
        blocks.append(spell)
    listening = pick_item(lesson_items(content.get("listening", [])), used, topic)
    if listening:
        blocks.append(_block("listening", "listening", 1, 10, item_id=listening))

    blocks.append(_block("speaking", "speaking", 2, 15, coming_soon=True))
    if writing_day(day):
        item = pick_item(lesson_items(content.get("letters", [])), used, topic)
        if item:
            blocks.append(_block("writing", "writing", 2, 20, item_id=item))
    else:
        item = pick_item(lesson_items(content.get("reading", [])), used, topic)
        if item:
            blocks.append(_block("reading", "reading", 2, 20, item_id=item))
    task = pick_item(lesson_items(content.get("tasks", [])), used, topic)
    if task:
        blocks.append(_block("task", "task", 2, 5, item_id=task))
    return {"day": day.isoformat(), "kind": "lesson", "topic": topic, "blocks": blocks}


def words_of_last_week(cards_introduced: dict, day: date) -> list[str]:
    """cards_introduced: {word_id: date introduced}. Words from the 6 days before `day`."""
    start = day - timedelta(days=6)
    return [w for w, d in sorted(cards_introduced.items(), key=lambda x: (x[1], x[0]))
            if start <= d < day]


# ---------------- faster pace when she knows her words ----------------
PERFECT_DAYS_FOR_BONUS = 3     # Paz's rule (22 Nov 2026): 3 study days in a row with every word right
WORD_BLOCKS = ("review", "new_words", "weekly_test")


def perfect_days_in_a_row(results) -> int:
    """results: iterable of (day, block, score, max) from block_result.
    Counts the most recent study days (days with word practice) where every word block
    was 100% right on the first try. Rest days without word practice don't break the run."""
    by_day: dict = {}
    for day, block, score, mx in results:
        if block in WORD_BLOCKS and mx:
            by_day.setdefault(day, []).append((score or 0) >= mx)
    run = 0
    for day in sorted(by_day, reverse=True):
        if all(by_day[day]):
            run += 1
        else:
            break
    return run


def bonus_words(content, introduced: set, reserved=(), limit: int = NEW_WORDS_PER_DAY) -> list[str]:
    """The next new words for a bonus mini-lesson, skipping today's planned words (reserved)."""
    return next_new_words(content, set(introduced) | set(reserved), limit)


# ---------------- weekly tests decide when she is ready for a level test ----------------
# A Saturday test "passes" when all these are reached (Paz: the app decides, not him).
PASS_MARKS = {"words": 0.85, "listening": 0.70, "reading": 0.70, "writing": 0.75}
PASSES_NEEDED = 2          # two weekly tests in a row
MAX_WEEKS_WITHOUT_CHECK = 8


def weekly_results(rows, items_by_id) -> list[dict]:
    """rows: (day, block_key, content_id, score, max) from block_result on test Saturdays.
    Returns one dict per Saturday (oldest first) with the share right per area, using the
    A2 questions for listening/reading, plus the B1 share as a sign of B1 progress."""
    weeks: dict = {}
    for day, key, cid, score, mx in rows:
        if not mx:
            continue
        w = weeks.setdefault(str(day), {"day": str(day), "_": {}})
        if key == "weekly_test":
            area, level = "words", None
        elif key == "writing":
            area, level = "writing", None
        elif key.startswith("test_"):
            area = key.split("_")[1]
            level = (items_by_id.get(cid) or {}).get("level") or key.rsplit("_", 1)[1].upper()
        else:
            continue
        acc = w["_"].setdefault((area, level), [0, 0])
        acc[0] += score or 0
        acc[1] += mx
    out = []
    for day in sorted(weeks):
        parts = weeks[day]["_"]
        res = {"day": day}
        for area in ("words", "writing"):
            if (area, None) in parts:
                s, m = parts[(area, None)]
                res[area] = s / m
        for area in ("listening", "reading"):
            if (area, "A2") in parts:
                s, m = parts[(area, "A2")]
                res[area] = s / m
            if (area, "B1") in parts:
                s, m = parts[(area, "B1")]
                res[area + "_b1"] = s / m
        # judge only the areas this Saturday tested (e.g. no word test in a week without new words)
        tested = [a for a in PASS_MARKS if a in res]
        res["missing"] = [a for a in tested if res[a] < PASS_MARKS[a]]
        res["passed"] = bool({"listening", "reading"} & set(tested)) and not res["missing"]
        out.append(res)
    return out


def level_check_due(weeks: list[dict], last_check: date | None, today: date) -> tuple[bool, str]:
    """weeks: weekly_results() after the last level check. True when the last two passed,
    or when 8 weeks went by without a level check."""
    recent = weeks[-PASSES_NEEDED:]
    if len(recent) == PASSES_NEEDED and all(w["passed"] for w in recent):
        return True, "passed the last two weekly tests"
    if last_check and (today - last_check).days >= 7 * MAX_WEEKS_WITHOUT_CHECK:
        return True, f"{MAX_WEEKS_WITHOUT_CHECK} weeks since the last level test"
    return False, ""
