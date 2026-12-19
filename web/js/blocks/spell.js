// "Write it": Saba types German herself. 3 words a day, and on some days one whole sentence.
// Forgiving check: big/small letters, ae/oe/ue/ss for ä/ö/ü/ß and full stops do not matter.
// Wrong: "Try again 💪" with a gentle help. After a few tries the answer is shown and she copies it.
import { api } from "../api.js";
import { player } from "../audio.js";
import { S } from "../strings.js";
import { actionBar, button, flaggedPicture, h, hint, say, screen, split, steps, wait } from "../ui.js";

export function norm(s) {
  return (s || "").toLowerCase()
    .replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss")
    .replace(/[.,!?;:"„“”'’«»()-]/g, " ").replace(/\s+/g, " ").trim();
}

const UMLAUTS = ["ä", "ö", "ü", "ß", "Ä", "Ö", "Ü"];

function umlautKeys(input) {
  return h("div", { class: "umlaut-keys" }, ...UMLAUTS.map((ch) => h("button", {
    class: "btn key", type: "button", lang: "de",
    onclick: () => {
      const a = input.selectionStart ?? input.value.length, b = input.selectionEnd ?? a;
      input.value = input.value.slice(0, a) + ch + input.value.slice(b);
      input.focus();
      input.setSelectionRange(a + 1, a + 1);
    },
  }, ch)));
}

/** One typing task. check(text) -> "right" | {msg, help} ; returns true if right without seeing the answer. */
function typeTask(root, { top, left, answer, check, maxTries, onWrong }) {
  return new Promise((resolve) => {
    const input = h("input", { type: "text", lang: "de", class: "spell-input", autocomplete: "off",
      autocapitalize: "off", spellcheck: "false" });
    const msg = h("div", { class: "feedback" });
    const help = h("div", { class: "spell-help" });
    let tries = 0;
    let shown = false;
    const box = screen(root, ...top, split(left, [say(S.typeIt), input, umlautKeys(input), msg, help]));
    const bar = actionBar(box);
    const finish = async (ok) => {
      input.disabled = true;
      bar.replaceChildren();
      await wait(1300);
      resolve(ok);
    };
    const doCheck = () => {
      const text = input.value.trim();
      if (!text) return input.focus();
      const res = check(text);
      if (res === "right") {
        msg.className = "feedback good";
        msg.textContent = "🎉 " + answer;
        return finish(!shown);
      }
      tries++;
      if (onWrong) onWrong(text);
      msg.className = "feedback soft";
      msg.textContent = S.tryAgain.icon + " " + (res.msg || S.tryAgain.en);
      help.replaceChildren(...(res.help ? [res.help] : []));
      if (tries >= maxTries && !shown) {
        shown = true;
        msg.textContent = S.copyIt.icon + " " + S.copyIt.en;
        help.replaceChildren(h("div", { class: "spell-answer", lang: "de" }, answer));
        input.value = "";
        bar.append(button(S.next, () => finish(false)));
      }
      input.focus();
    };
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") doCheck(); });
    bar.append(button(S.check, doCheck, "primary"));
    setTimeout(() => input.focus(), 50);
  });
}

function wordCheck(w) {
  const target = norm(w.de);
  const bare = w.article && w.de.startsWith(w.article + " ") ? norm(w.de.slice(w.article.length + 1)) : null;
  return (text) => {
    const t = norm(text);
    if (t === target) return "right";
    if (bare && t === bare) return { msg: S.addArticle.en };
    // first letters right: show how many letters the word has
    // help: the first letter of each word, then one line per letter
    return { help: h("div", { class: "spell-hint", lang: "de" },
      w.de.split(" ").map((p) => p[0] + "＿".repeat(p.length - 1)).join("  ")) };
  };
}

function sentenceCheck(ex) {
  const want = norm(ex.de).split(" ");
  return (text) => {
    const got = norm(text).split(" ");
    if (got.join(" ") === want.join(" ")) return "right";
    // show the words she already has right, in their places
    const shown = ex.de.replace(/[.,!?]/g, "").split(/\s+/).map((wd, i) => {
      const ok = norm(wd) === got[i];
      return h("span", { class: "spell-word" + (ok ? " ok" : "") }, ok ? wd : "＿＿");
    });
    return { help: h("div", { class: "spell-hint", lang: "de" }, ...shown) };
  };
}

export async function run(root, block) {
  const words = block.words || [];
  const total = words.length + (block.sentence ? 1 : 0);
  let score = 0;
  for (let i = 0; i < words.length; i++) {
    const w = words[i];
    const left = h("div", { class: "word-card" },
      flaggedPicture(w.picture, w.en, { item: w.id, label: w.de }, { caption: w.en }),
      h("div", { class: "en" }, " ", hint(w.hint_am, w.id)),
      player(w.audio, { autoplay: true, compact: true }));
    if (await typeTask(root, { top: [steps(i + 1, total), say(S.writeWord)], left, answer: w.de,
      check: wordCheck(w), maxTries: 3 })) score++;
  }
  if (block.sentence) {
    const ex = block.sentence;
    const left = h("div", { class: "phrase" }, h("div", { class: "muted" }, "🇬🇧 " + ex.en),
      player(ex.audio, { autoplay: true }));
    const tries = [];
    const ok = await typeTask(root, { top: [steps(total, total), say(S.writeSentence)], left, answer: ex.de,
      check: sentenceCheck(ex), maxTries: 3, onWrong: (t) => tries.push(t) });
    if (ok) score++;
    api.post("/api/writing", { kind: "sentence", prompt_id: block.sentence_word || null,
      text: tries.length ? tries[0] : ex.de, auto_score: ok ? 1 : 0 }).catch(() => {});
  }
  return { score, max: total };
}
