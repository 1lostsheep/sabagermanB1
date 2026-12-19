// Extra practice any time, counted towards today's time goal.
// A round: flashcards of her words, one sentence to build, 2 words to write (sometimes a sentence), and one listening/reading/task she has done before.
// Extra practice does not change the flashcard schedule.
import { api } from "../api.js";
import { runCards } from "../blocks/review.js";
import { buildSentence } from "../blocks/wordorder.js";
import { go } from "../main.js";
import { S } from "../strings.js";
import { actionBar, button, celebrate, goalBar, h, say, screen, t, updateCounters } from "../ui.js";

const EXTRA = {
  listening: () => import("../blocks/listening.js"),
  reading: () => import("../blocks/reading.js"),
  task: () => import("../blocks/task.js"),
};
const MAX_STEP_SECONDS = 20 * 60; // ignore time when she walked away

async function timed(fn) {
  const t0 = Date.now();
  const res = await fn();
  const seconds = Math.min(MAX_STEP_SECONDS, Math.round((Date.now() - t0) / 1000));
  const state = await api.post("/api/time", { seconds }).catch(() => null);
  if (state) updateCounters(state);
  return [res, state];
}

async function bonusRound(root) {
  const bonus = await api.get("/api/bonus").catch(() => null);
  if (!bonus || !bonus.bonus_ready || !bonus.words.length) return false;
  await celebrate(root, S.bonusIntro, {}, 2200);
  const mod = await import("../blocks/newwords.js");
  await timed(() => mod.run(root, { words: bonus.words }));   // also adds them to her flashcards
  await api.post("/api/bonus/done").catch(() => {});
  return true;
}

export async function render(root) {
  const before = await api.get("/api/state");
  // bonus words only after the day's two parts are finished
  const partsDone = !before.sittings || [1, 2].every((n) => !before.sittings[n] || !before.sittings[n].blocks || before.sittings[n].done >= before.sittings[n].blocks);
  if (partsDone && (await bonusRound(root))) return summary(root, before, null);
  const data = await api.get("/api/practice");
  if (!data.cards.length) {
    const box = screen(root, say({ icon: "🌱", en: "Learn some new words first. Then you can practise here.", am: "መጀመሪያ አዳዲስ ቃላትን ተማሪ። ከዚያ እዚህ መለማመድ ትችያለሽ።" }));
    actionBar(box).append(button(S.home, () => go(""), "primary"));
    return;
  }
  let [res, state] = await timed(() => runCards(root, data.cards, { record: false }));
  if (data.sentence) [, state] = await timed(() => buildSentence(root, data.sentence));
  if (data.spell && data.spell.words.length) {
    const spell = await import("../blocks/spell.js");
    [, state] = await timed(() => spell.run(root, data.spell));
  }
  if (data.extra && EXTRA[data.extra.type]) {
    const mod = await EXTRA[data.extra.type]();
    [, state] = await timed(() => mod.run(root, { item: data.extra.item }));
  }
  return summary(root, before, res, state);
}

async function summary(root, before, res, state = null) {
  state = state || (await api.get("/api/state"));
  if (before.minutes_today < before.goal_minutes && state.minutes_today >= state.goal_minutes) {
    await celebrate(root, S.goalDone, {}, 2200);
  }
  const left = state.goal_minutes - state.minutes_today;
  const box = screen(root, h("div", { class: "celebrate" }, h("div", { class: "big-ico" }, res ? "🌟" : "🚀"), h("h1", {}, t(S.wellDone)),
      res ? h("h2", {}, `🃏 ${res.score} / ${res.max}`) : h("h2", {}, "✨ 5 new words")),
    goalBar(state.minutes_today, state.goal_minutes));
  const bar = actionBar(box);
  bar.append(button(left > 0 ? { ...S.keepGoing, en: t(S.keepGoing, { left }) } : S.practiseMore, () => render(root), left > 0 ? "primary" : ""));
  bar.append(button(S.home, () => go(""), left > 0 ? "" : "primary"));
}
