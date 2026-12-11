// Paz's page: weekly summary, placement levels (with override), recordings, hint flags, API usage.
import { api } from "../api.js";
import { go } from "../main.js";
import { h, screen } from "../ui.js";

const LEVEL_NAME = { below_a2: "below A2", a2: "A2", b1: "B1" };
const AREAS = [["speaking", "Speaking"], ["writing", "Writing"], ["listening_reading", "Listening + Reading (DTZ area)"],
               ["listening", "Listening"], ["reading", "Reading"], ["vocabulary", "Vocabulary (info)"]];

async function login(root) {
  return new Promise((resolve) => {
    const pin = h("input", { type: "password", inputmode: "numeric", maxlength: "8", placeholder: "PIN" });
    const msg = h("div", { class: "muted" });
    const tryLogin = async () => {
      try { await api.post("/api/paz/login", { pin: pin.value }); resolve(); }
      catch { msg.textContent = "Wrong PIN. It is PAZ_PIN in the .env file (default 1234). Number pad: check Num Lock is on."; pin.value = ""; }
    };
    pin.addEventListener("keydown", (e) => e.key === "Enter" && tryLogin());
    screen(root, h("div", { class: "paz" }, h("h1", {}, "🔒 Paz"), pin, msg,
      h("div", { class: "stat-row" }, h("button", { class: "btn", onclick: tryLogin }, "Open"),
        h("button", { class: "btn", onclick: () => go("") }, "Back to Saba"))));
    pin.focus();
  });
}

export async function render(root) {
  let d;
  try { d = await api.get("/api/paz/summary"); }
  catch (e) {
    if (e.status !== 401) throw e;
    await login(root);
    d = await api.get("/api/paz/summary");
  }
  const words = (await api.get("/api/paz/words")).words;
  const maxMin = Math.max(30, ...d.days.map((x) => x.minutes));
  const kpi = (n, l) => h("div", { class: "card" }, h("div", { class: "kpi" }, n ?? "–"), h("div", { class: "muted" }, l));

  const levels = d.placement ? h("table", {},
    h("tr", {}, h("th", {}, "Area"), h("th", {}, "Auto"), h("th", {}, "Your override")),
    ...AREAS.map(([key, label]) => {
      const sel = h("select", {
        onchange: async () => { await api.post("/api/paz/override", { area: key, level: sel.value }); render(root); },
      }, h("option", { value: "" }, "—"), ...Object.entries(LEVEL_NAME).map(([v, n]) =>
        h("option", { value: v, selected: d.placement.override && d.placement.override[key] === v }, n)));
      return h("tr", {}, h("td", {}, label), h("td", {}, LEVEL_NAME[d.placement.auto?.[key]] || "–"),
        h("td", {}, key === "vocabulary" ? "" : sel));
    })) : h("p", {}, "Placement test not done yet.");

  screen(root, h("div", { class: "paz", style: "display:flex;flex-direction:column;gap:16px" },
    h("h1", {}, "Weekly summary"),
    (() => {
      const inp = h("input", { type: "text", inputmode: "numeric", value: String(d.goal_minutes), style: "width:5em" });
      const msg = h("span", { class: "muted" });
      return h("div", { class: "card" }, h("b", {}, "Daily goal for Saba this week: "), inp, " minutes ",
        h("button", { class: "btn", onclick: async () => {
          try { await api.post("/api/paz/goal", { minutes: Number(inp.value) }); msg.textContent = " Saved ✓"; }
          catch { msg.textContent = " Use a number from 5 to 180."; }
        } }, "Save"), msg,
        h("div", { class: "muted" }, "It rises by 5 minutes every Monday until 75. Saving sets this week's goal; the weekly rise continues from there."),
        h("div", {}, h("b", {}, "Perfect word days in a row: "), String(d.perfect_days),
          h("span", { class: "muted" }, " — at 3 she gets 5 bonus new words in 'Keep going' (once a day).")));
    })(),
    h("div", { class: "muted" }, `7 days up to ${d.today}`),
    h("div", { class: "grid" },
      kpi(d.minutes_week + " min", "studied this week"),
      kpi(d.streak, "day streak"),
      kpi(d.words_learned_week, "new words this week"),
      kpi(`${d.words_known} / ${d.words_total}`, `words known / met (of ${d.words_available} available)`),
      kpi(d.review_accuracy === null ? "–" : d.review_accuracy + "%", `flashcards right first time (${d.reviews} answers)`),
      kpi(d.letters_week, "letters practised")),
    (() => {
      const r = d.readiness, pct = (x) => (x === undefined ? "–" : Math.round(100 * x) + "%");
      const LV = { below_a2: "below A2", a2: "A2", b1: "B1" };
      const status = r.due
        ? `✅ The next Saturday is a level test (${r.why}).`
        : r.weeks.length
          ? `Not yet. Last test still needs: ${(r.weeks[r.weeks.length - 1].missing || []).join(", ") || "one more pass in a row"}.`
          : "No Saturday test yet since the last level test.";
      return h("div", { class: "card" }, h("h2", {}, "Weekly tests → next level test"),
        h("p", {}, h("b", {}, status)),
        h("p", { class: "muted" }, "The app decides on its own: two Saturday tests in a row with words ≥85%, " +
          "listening and reading ≥70% (A2 questions) and letter gap-fill ≥75% → the next Saturday is a level test. " +
          "After 8 weeks it comes anyway. B1 columns show progress towards B1 (60%+ is a good sign)."),
        r.weeks.length ? h("table", {},
          h("tr", {}, ...["Saturday", "Words", "Listening A2", "B1", "Reading A2", "B1", "Letter", "Passed"].map((x) => h("th", {}, x))),
          ...r.weeks.map((w) => h("tr", {}, h("td", {}, w.day), h("td", {}, pct(w.words)), h("td", {}, pct(w.listening)),
            h("td", {}, pct(w.listening_b1)), h("td", {}, pct(w.reading)), h("td", {}, pct(w.reading_b1)),
            h("td", {}, pct(w.writing)), h("td", {}, w.passed ? "✅" : "–")))) : null,
        d.level_history.length ? h("div", {}, h("h3", {}, "Levels over time"), h("table", {},
          h("tr", {}, ...["Date", "Test", "Speaking", "Writing", "Listen+Read", "Vocabulary"].map((x) => h("th", {}, x))),
          ...d.level_history.map((x) => h("tr", {}, h("td", {}, x.finished), h("td", {}, x.kind === "placement" ? "Placement" : "Level test"),
            ...["speaking", "writing", "listening_reading", "vocabulary"].map((a) => h("td", {}, LV[x.levels[a]] || "–")))))) : null,
        h("p", { class: "muted" }, "Speaking is self-rated until the AI speaking partner (Phase 2) can measure it."));
    })(),
    wordList(words),
    h("div", { class: "card" }, h("h2", {}, "Minutes per day"),
      h("table", {}, ...d.days.map((x) => h("tr", {},
        h("td", { style: "width:110px" }, new Date(x.day + "T12:00").toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" })),
        h("td", {}, h("div", { class: "bar", style: `width:${Math.round(100 * x.minutes / maxMin)}%` })),
        h("td", { style: "width:120px" }, `${x.minutes} min · ${x.blocks} blocks`))))),
    h("div", { class: "card" }, h("h2", {}, "Weak spots"),
      h("p", {}, h("b", {}, "Block scores this week (lowest first): "),
        d.weak_blocks.filter((b) => b.percent !== null).map((b) => `${b.block} ${b.percent}%`).join(" · ") || "no data yet"),
      h("p", {}, h("b", {}, "Words she misses most: "),
        d.weak_words.map((w) => `${w.de} (${w.en}) ×${w.lapses}`).join(" · ") || "none yet")),
    h("div", { class: "card" }, h("h2", {}, "Levels"),
      d.placement && d.placement.finished ? h("div", { class: "muted" }, `Placement finished ${d.placement.finished.slice(0, 10)}. ` +
        (d.placement.outlook_pass ? "✅ These levels would pass the DTZ (B1 rule since 1 Nov 2026)." :
          "Not yet at the DTZ pass rule: B1 speaking + B1 in one other area + A2 in the third.")) : null,
      levels,
      d.recordings.length ? h("div", {}, h("h3", {}, "Her recordings"), ...d.recordings.map((r) =>
        h("div", {}, r.created_at.replace("T", " "), " ", h("audio", { controls: true, src: `/api/paz/recording/${r.id}` })))) : null,
      d.writings.length ? h("div", {}, h("h3", {}, "Latest writing"), ...d.writings.filter((w) => w.text).map((w) =>
        h("p", {}, h("b", {}, `${w.day} · ${w.kind}: `), h("span", { lang: "de" }, w.text)))) : null),
    h("div", { class: "card" }, h("h2", {}, `Pictures flagged as not clear (${d.picture_flags.length})`),
      d.picture_flags.length ? h("div", { class: "grid" }, ...d.picture_flags.map((f) =>
        h("div", { class: "card", style: "text-align:center" },
          h("img", { src: f.picture, style: "width:110px;height:110px;object-fit:contain" }),
          h("div", {}, h("b", { lang: "de" }, f.label || f.item_id)),
          h("div", { class: "muted" }, `${f.item_id} · flagged ${f.n}× · ${f.last.slice(0, 10)}`)))) :
        h("p", { class: "muted" }, "None."),
      h("p", { class: "muted" }, "To swap one: ask Claude Code, or find a better picture with " +
        "tools/arasaac.py and change \"picture\" in the batch's words.json. The flag disappears once the picture changes.")),
    h("div", { class: "card" }, h("h2", {}, `Amharic hints flagged by Saba (${d.hint_flags.length})`),
      d.hint_flags.length ? h("table", {}, ...d.hint_flags.map((f) => h("tr", {},
        h("td", {}, f.ts.slice(0, 10)), h("td", {}, f.item_id), h("td", { lang: "am" }, f.hint_text)))) :
        h("p", { class: "muted" }, "None. Fix flagged hints in the next /new-month batch.")),
    h("div", { class: "card" }, h("h2", {}, "Claude API this month"),
      h("p", {}, `${d.api_usage.calls} calls · ${d.api_usage.input_tokens + d.api_usage.output_tokens} tokens · ` +
        `≈ €${d.api_usage.est_cost_eur.toFixed(2)} of €${d.api_budget_eur} budget`),
      h("p", { class: "muted" }, "Used from Phase 2 (speaking, letter marking, monthly check).")),
    h("div", { class: "card muted" }, "Pictures: ARASAAC (arasaac.org) by Sergio Palao, Government of Aragón, CC BY-NC-SA. Voices: Google Cloud Text-to-Speech or Piper (see LICENSES.md)."),
    h("button", { class: "btn", onclick: () => go("") }, "← Back to Saba's app")));
}

// Saba's words: every word with picture, German, English and her status.
const STATUS = {
  known: { label: "⭐ Known", tip: "right several times in a row (moved up the review schedule)" },
  learning: { label: "🌱 Learning", tip: "met, not secure yet" },
  new: { label: "⏳ Not yet", tip: "comes in a later lesson" },
};
function wordList(words) {
  const grid = h("div", { class: "word-grid" });
  const count = (st) => words.filter((w) => w.status === st).length;
  let filter = "known";
  const buttons = {};
  const show = (st) => {
    filter = st;
    Object.entries(buttons).forEach(([k, b]) => b.classList.toggle("on", k === st));
    const list = words.filter((w) => st === "all" || w.status === st);
    grid.replaceChildren(...(list.length ? list.map((w) => h("div", { class: "word-tile " + w.status },
      h("img", { src: w.picture, alt: "" }),
      h("b", { lang: "de" }, w.de), h("span", { class: "muted" }, w.en),
      h("small", {}, STATUS[w.status].label + (w.lapses ? ` · wrong ${w.lapses}×` : ""))))
      : [h("p", { class: "muted" }, "No words here yet.")]));
  };
  const bar = h("div", { class: "filter-bar" }, ...["known", "learning", "new", "all"].map((st) => {
    const b = h("button", { class: "btn", onclick: () => show(st) },
      st === "all" ? `All (${words.length})` : `${STATUS[st].label} (${count(st)})`);
    buttons[st] = b;
    return b;
  }));
  show(count("known") ? "known" : "learning");
  return h("div", { class: "card" }, h("h2", {}, "Saba's words"),
    h("p", { class: "muted" }, "⭐ Known = " + STATUS.known.tip + ". 🌱 Learning = " + STATUS.learning.tip +
      ". ⏳ Not yet = " + STATUS.new.tip + "."),
    bar, grid);
}
