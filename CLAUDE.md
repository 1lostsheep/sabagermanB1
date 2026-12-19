# CLAUDE.md — Saba's German B1 Coach

Read README.md for the full plan. This file is the short version for every session.

## What this is
A local German-learning app for **Saba**, so she passes the **DTZ at B1**. Paz builds and maintains it with Claude Code and generates new content every month.

- **Exam rule (since 1 Nov 2026):** B1 in Speaking, B1 in one other area, and at least A2 in the third. Strategy: B1 in Speaking and Writing, and at least A2 in Listening and Reading.
- **Saba never uses a terminal.** A desktop icon opens the app full-screen in Chrome (`--app --start-fullscreen`).

## Family (use these real names in content)
- **Saba Schmitz**: the learner. She is married to Paz (Pascal Schmitz) and lives in Mönchengladbach.
- Saba has **three children**:
  - **Marcus Schmitz**: son, 20 (finished school).
  - **Phillip Schmitz**: son, 18, in Klasse 12.
  - **Amariam Schmitz**: daughter, 13, in Klasse 8.
- The two younger ones are at secondary school, so school content should be about secondary school (Elternsprechtag, Klassenfahrt, Zeugnis, Entschuldigung), not primary school. Parent letters to school are mostly about Amariam.

## Fixed decisions (ask Paz before changing any of these)
- Target machine: an Ubuntu 24.04 LTS laptop. Linux first, but keep it portable to Windows (no Linux-only code in `app/`).
- A local web app: a Python 3 + Flask backend, a vanilla JS front end (no build step), and SQLite in `data/coach.db`. It binds to 127.0.0.1 only. Saba's data never leaves the laptop.
- Offline first. Daily lessons run on content prepared in advance: versioned JSON in `content/batches/<YYYY-MM>/` plus media in `content/media/`.
- The Claude API is used **only** for speaking practice, letter marking and the monthly assessment/re-plan (Phase 2+).
  - The key comes from `.env` and is never committed.
  - Every call must go through `app/usage.py`, which keeps the monthly counter and checks the budget.
- Speech: faster-whisper on the laptop for STT (Phase 2).
- Lesson audio is rendered once, when content is built, with **Google Cloud Text-to-Speech** (`TTS_ENGINE=google`, Paz's choice on 9 Nov 2026, because Piper sounded too robotic to Saba). Only lesson text goes to Google, never Saba's data, and the app still plays the files offline.
- **Piper** stays as the free offline fallback (`TTS_ENGINE=piper`) and is the planned live voice for the Phase 2 speaking partner.
- The engines are in `tools/tts.py`; `tools/voice_samples.py` lets Saba compare voices.
- Content is written by **Claude Code** through `/new-month`, then validated and rendered by `tools/build_batch.py`. It does not go through the API.
- Pictures are **ARASAAC** pictograms (free, CC BY-NC-SA, made for language learners; Paz's choice on 10 Nov 2026), written as `"picture": "arasaac:<id>"`. Find ids with `.venv/bin/python tools/arasaac.py <German word>` and **look at the candidates** before choosing; prefer colourful pictures that show the situation. OpenMoji hexcodes still work as a fallback. Keep `LICENSES.md` up to date whenever a new media source is added.
- **Weekly tests decide when she is ready for a level test (Paz, 22 Nov 2026), not Paz.** Saturday = test: words of the week, 2 fresh listening + 2 fresh reading items marked `"test": true` (one A2, one B1 each, never used in lessons) and a letter gap-fill. Two Saturdays in a row with words ≥85%, listening/reading A2 ≥70%, letter ≥75% (areas not tested that week are skipped) → the next Saturday is automatically a **level test** (`content/placement/lc<n>/`, same format as the placement test, fresh questions). After 8 weeks without one it comes anyway. Rules in `app/lesson_plan.py` (`weekly_results`, `level_check_due`).
- Saba (and Paz) can flag a picture as "not clear" with the 🚩 under it. Flags show on Paz's page. `/new-month` replaces flagged pictures.

## Design rules for Saba (most important)
1. Explanations are in **very simple English (A2)**, with an **icon** next to every instruction.
2. Every hard word or rule has an **optional Amharic hint** she can tap. Hints are **off by default**, and she can flag a hint that is wrong.
3. Every new word has a **picture and audio**. In picture questions the **English meaning is written under each picture** (Paz, 11 Dec 2026); placement and level tests stay without captions.
4. **One task per screen**, big buttons, very little text, **at most 5 new words per lesson**. After 3 study days in a row with every word right, she gets one bonus mini-lesson of 5 more new words per day in "Keep going" (Paz, 22 Nov 2026).
5. Audio can **always be replayed and slowed down** (1×, 0.75×, 0.6×).
6. **Warm tone**:
   - no red crosses and no error red; say "Try again 💪" instead;
   - praise effort;
   - greet her by name;
   - keep the streak and "words I know" visible.
7. **No grammar jargon.** Show grammar visually:
   - coloured blocks for word order, with the verb always orange and always in slot 2;
   - article colours: der = blue, die = purple, das = green.
8. Order of skills: listen, then speak, then read, then write.
9. **She writes every day (Paz, 19 Dec 2026).** The "✍️ Write it" block (`spell`, sitting 1, also on Saturdays) has her type 3 words (today's new words, else words she has met). On days without a letter she also types one whole sentence from a word's `example`. "Keep going" has 2 words to type and sometimes a sentence. The check is forgiving (capitals, ae/oe/ue/ss, punctuation); there are ä ö ü ß buttons, and after 3 tries the answer is shown to copy.

## Layout
- `app/`: the Flask server (`server.py`) and pure logic, kept separate from Flask so it can be tested:
  - `srs.py`: Leitner spaced repetition;
  - `streak.py`: streak and words known;
  - `scoring.py`: levels and exercise scoring;
  - `lesson_plan.py`: the daily plan;
  - `content.py`: loading and validating content.
- `web/`: `index.html`, `css/app.css`, `js/main.js` (router), and `js/screens/*.js` with one module per screen.
- `content/FORMAT.md`: **the content JSON spec**. Read it before touching content.
- `tools/build_batch.py`: validates a batch, fetches pictures (ARASAAC) and renders audio (via `tools/tts.py`: Google or Piper).
- `launcher/`: the desktop file, the systemd user service and `launch.sh`.
- `tests/`: pytest.

## Commands
```bash
./setup.sh                      # one-time install on the laptop (idempotent)
.venv/bin/python -m app.server  # run the server by hand (http://127.0.0.1:8765)
.venv/bin/pytest -q             # tests
.venv/bin/python tools/build_batch.py 2026-11          # validate + fetch pictures + render audio
.venv/bin/python tools/build_batch.py 2026-11 --check  # validate only
.venv/bin/python tools/build_batch.py all --force      # re-record all audio (e.g. after changing voice)
.venv/bin/python tools/voice_samples.py                # compare Google voices
```
The monthly content workflow is `/new-month` (see `.claude/commands/new-month.md`).

## Phases
1. **Phase 1 (done):** placement test, daily lesson runner, flashcards with SRS, progress screen, Paz's page, content pipeline and the first batch. Speaking and AI marking show "coming soon" cards.
2. **Phase 2:** voice speaking partner (whisper, Claude, Piper) and AI letter marking.
3. **Phase 3:** monthly mock DTZ, level estimates, automatic re-plan and weekly email to Paz. (A daily time goal already exists: 30 min, +5 every Monday, up to 75.)
4. **Phase 4:** monthly content refresh from her report.

## Working style
- Small steps, with a commit after each working step.
- Ask Paz when the README doesn't answer something; don't guess.
- Never commit `.env` or `data/`.
