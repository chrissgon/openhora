// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/social/lines.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; the lines are translated to English, each with one emoji from a closed list; the chat pools (generic, calm, coffee, reading, jokes, and the sport, shows and games pools of the traits) are rewritten as threads: an opener with its own replies, a reply with the opener's answer, and the listener's emote; the invitations carry their own replies; the source's work, gossip, money, bet, mirror, TV, video game, arcade and rock-paper-scissors pools and the catchphrases are not ported; timeLine keeps only a greeting by the hour of the viewer's clock (morning, afternoon, evening), passed in; the placeholder nome is name.
//
// MIT License
//
// Copyright (c) 2026 Márcio Junior // validate: allow english-only -- the copyright holder's name
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in all
// copies or substantial portions of the Software.
//
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
// IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
// FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
// AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
// LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
// OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
// SOFTWARE.

// The short lines of idle figures (the bubbles): a fixed table, no model. `{name}` is the other figure's shown name and `{a}`, `{b}` the score. Nothing here
// depends on the speaker's gender, and no line states anything about real work, projects, colleagues, money or the clock (decision D7 of WP-IDLE; the one
// clock line is a greeting by the hour of the viewer's own clock, passed in), and every line ends with an emoji of `EMOJI`. Pure.

/** @typedef {readonly string[]} Pool */

/** @typedef {"chat" | "coffee" | "jokes" | "sport" | "shows" | "games" | "reading" | "calm"} Topic */
/** @typedef {{ text: string, then: string | null }} Reply */
/** @typedef {{ id: string, topic: Topic, kind: "question" | "joke" | "statement", opener: string, replies: readonly Reply[], emote: string | null }} Thread */
/** @typedef {{ opener: string, replies: readonly Reply[] }} Invite */

/** The only emoji a line or an emote may hold: one code point each, drawn as an emoji by default (no U+FE0F, no U+200D). */
export const EMOJI = Object.freeze(["☕", "⚽", "⛄", "✨", "⭐", "🃏", "🌊", "🌌", "🌍", "🌙", "🌞", "🌴", "🌸", "🌾", "🌿", "🍀", "🍕", "🍚", "🍜", "🍦", "🍫", "🍬", "🍳", "🍵", "🍿", "🎉", "🎧", "🎨", "🎬", "🎭", "🎮", "🎲", "🎵", "🎶", "🏃", "🏆", "🏊", "🏓", "🐉", "🐟", "🐢", "🐦", "🐱", "🐶", "🐻", "👃", "👋", "👍", "👏", "💛", "💡", "💤", "💥", "💪", "💬", "📕", "📖", "📚", "📜", "📣", "📰", "📺", "🔍", "😂", "😄", "😅", "😆", "😊", "😋", "😌", "😎", "😏", "😒", "😢", "😤", "😮", "🙂", "🙆", "🙇", "🙈", "🙌", "🙏", "🤔", "🤝", "🥚", "🥛", "🥨", "🦉", "🧀", "🧘", "🧩"]);

/** @param {[string, string?][]} rs @returns {readonly Reply[]} */
const replies = (rs) => Object.freeze(rs.map(([text, then]) => Object.freeze({ text, then: then ?? null })));
/** @param {string} id @param {Topic} topic @param {Thread["kind"]} kind @param {string} opener @param {[string, string?][]} rs @param {string | null} emote @returns {Thread} */
const th = (id, topic, kind, opener, rs, emote) => Object.freeze({ id, topic, kind, opener, replies: replies(rs), emote });
/** @param {string} opener @param {[string, string?][]} rs @returns {Invite} */
const inv = (opener, rs) => Object.freeze({ opener, replies: replies(rs) });

/** @type {readonly Thread[]} */
export const THREADS = Object.freeze([
  // chat
  th("chat-trip", "chat", "question", "Any trip you dream of? 🌍", [["A quiet beach somewhere! 🌴", "Sounds lovely! 😊"], ["Somewhere with snow! ⛄", "Brr, but lovely! ⛄"], ["Anywhere with good food! 🍜", "Now that's a plan! 😄"]], null),
  th("chat-pets", "chat", "question", "Cats or dogs? 🐶", [["Cats, always! 🐱", "Fair enough! 🙂"], ["Dogs, of course! 🐶", "Good answer! 😄"], ["Both! Why choose? 😄", "Ha, smart! 😄"]], null),
  th("chat-holiday", "chat", "statement", "I could use a holiday. 🌴", [["Don't we all? 😅", "So true! 😅"], ["Same here! 🙌"], ["You deserve one! 😊", "Aw, thanks! 😊"]], "😅"),
  th("chat-food", "chat", "question", "What's your favourite food? 🍕", [["Pizza, no doubt! 🍕", "Now I'm hungry! 😋"], ["Anything with rice! 🍚", "Simple and good! 😋"], ["Does ice cream count? 🍦", "Ice cream always counts! 🍦"]], null),
  th("chat-plant", "chat", "statement", "This plant looks so happy. 🌿", [["It does! So green! 🌿"], ["It brightens the room! 😊", "It really does! 🌿"]], "😊"),
  th("chat-music", "chat", "question", "Do you like music? 🎵", [["Love it! 🎶", "Same here! 🎶"], ["All kinds! 🎧", "Me too! 🎧"], ["Mostly calm songs. 🎵", "Nice and relaxing! 😌"]], null),
  th("chat-quiet", "chat", "statement", "Nice and quiet here. 😌", [["So peaceful. 😌"], ["I like it this way! 🙂", "Me too! 🙂"]], "😌"),
  th("chat-snacks", "chat", "question", "Sweet or salty snacks? 🍿", [["Sweet, every time! 🍫", "Good choice! 😋"], ["Salty, please! 🥨", "Good choice! 😋"], ["Both at once! 😄", "Bold move! 😄"]], null),
  th("chat-light", "chat", "statement", "I love the light in here. ✨", [["It's so cosy! ✨"], ["My favourite spot! 😊", "Mine too! 😊"]], "💛"),
  th("chat-season", "chat", "question", "Summer or winter? 🌞", [["Summer! Sun and sea! 🌊", "Nice pick! 🌞"], ["Winter! Cosy blankets! ⛄", "So cosy! ⛄"], ["Spring, actually! 🌸", "Ooh, good one! 🌸"]], null),
  th("chat-owl", "chat", "question", "Early bird or night owl? 🦉", [["Early bird! 🐦", "Respect! 🐦"], ["Night owl, for sure! 🦉", "Like our owl! 🦉"], ["A bit of both! 😄", "Makes sense! 🙂"]], null),
  th("chat-drawing", "chat", "statement", "I started drawing again. 🎨", [["Oh, show me some! 🎨", "Sure, later! 😊"], ["That's lovely! 😊", "Thanks! Little doodles, mostly. 🙂"], ["What do you draw? 🤔", "Little animals, mostly! 🐱"]], "💛"),
  // coffee
  th("coffee-strong", "coffee", "statement", "This coffee is strong! ☕", [["Just how I like it! 😄"], ["Too strong for me! 😅", "More for me, then! ☕"], ["That's the good stuff! ☕"]], "😮"),
  th("coffee-tea", "coffee", "question", "Tea or coffee? 🍵", [["Coffee, always! ☕", "Good choice! ☕"], ["Tea, please! 🍵", "Fair enough! 🍵"], ["Hot chocolate! 🍫", "Ooh, even better! 🍫"]], null),
  th("coffee-best", "coffee", "statement", "Coffee time is the best time. ☕", [["Can't argue with that! ☕"], ["Cheers to that! 🙌", "Cheers! ☕"]], "☕"),
  th("coffee-how", "coffee", "question", "How do you take your coffee? ☕", [["Black, no sugar. ☕", "Classic! ☕"], ["With lots of milk! 🥛", "Smooth! 😋"], ["Sweet, very sweet! 🍬", "Ha, noted! 😄"]], null),
  th("coffee-smell", "coffee", "statement", "I smell fresh coffee! ☕", [["Me too! So good! ☕", "The best! 😋"], ["Best smell ever! 😋"]], "👃"),
  // jokes
  th("joke-eggs", "jokes", "joke", "Why don't eggs tell jokes? They'd crack up! 🥚", [["Hahaha! 😂"], ["Good one! 😆", "Thank you, thank you! 🙇"], ["Oh no, that's terrible! 😂", "You laughed, though! 😄"], ["Ha! Egg-cellent! 🥚"]], null),
  th("joke-bear", "jokes", "joke", "A bear with no teeth? A gummy bear! 🐻", [["Hahaha! 😂"], ["Good one! 😆", "Thank you, thank you! 🙇"], ["Oh no, that's terrible! 😂", "You laughed, though! 😄"], ["Ha! So cute! 🐻"]], null),
  th("joke-beard", "jokes", "joke", "I hated beards, but then one grew on me. 😄", [["Hahaha! 😂"], ["Good one! 😆", "Thank you, thank you! 🙇"], ["Oh no, that's terrible! 😂", "You laughed, though! 😄"]], null),
  th("joke-cheese", "jokes", "joke", "Cheese that isn't yours? Nacho cheese! 🧀", [["Hahaha! 😂"], ["Good one! 😆", "Thank you, thank you! 🙇"], ["Oh no, that's terrible! 😂", "You laughed, though! 😄"], ["Ha! Nacho best joke! 🧀", "Hey! 😄"]], null),
  th("joke-letters", "jokes", "joke", "I know 25 letters of the alphabet. I don't know y. 😄", [["Hahaha! 😂"], ["Good one! 😆", "Thank you, thank you! 🙇"], ["Oh no, that's terrible! 😂", "You laughed, though! 😄"]], null),
  th("joke-scarecrow", "jokes", "joke", "A scarecrow won a prize: outstanding in his field! 🌾", [["Hahaha! 😂"], ["Good one! 😆", "Thank you, thank you! 🙇"], ["Oh no, that's terrible! 😂", "You laughed, though! 😄"]], null),
  th("joke-gravity", "jokes", "joke", "I'm reading a book on gravity. Can't put it down! 📚", [["Hahaha! 😂"], ["Good one! 😆", "Thank you, thank you! 🙇"], ["Oh no, that's terrible! 😂", "You laughed, though! 😄"], ["Ha! Heavy reading! 📚"]], null),
  th("joke-fish", "jokes", "joke", "Why are fish so smart? They live in schools! 🐟", [["Hahaha! 😂"], ["Good one! 😆", "Thank you, thank you! 🙇"], ["Oh no, that's terrible! 😂", "You laughed, though! 😄"], ["Ha! Fin-tastic! 🐟"]], null),
  // sport
  th("sport-run", "sport", "question", "Fancy a run outside sometime? 🏃", [["Sure, at an easy pace! 🏃", "Deal! 🤝"], ["Only if we stop for ice cream! 🍦", "Deal! 🍦"]], null),
  th("sport-stretch", "sport", "statement", "Stretching feels so good. 🙆", [["Wise move! 👍"], ["I should do that more! 😅", "Join me next time! 🙆"]], "👍"),
  th("sport-play", "sport", "question", "Do you play any sport? ⚽", [["A bit of football! ⚽", "Nice! 💪"], ["Just table tennis here! 🏓", "Ha, me too! 🏓"], ["Swimming, when I can! 🏊", "Nice! 💪"]], null),
  th("sport-backhand", "sport", "statement", "I should practise my backhand. 🏓", [["Practice makes perfect! 🏓", "True! 😄"], ["Your backhand is fine! 😄", "Thanks! 😊"]], "💪"),
  // shows
  th("shows-watching", "shows", "question", "Watching any good shows? 📺", [["A mystery series! 🔍", "Ooh, nice! 😮"], ["Old cartoons, honestly! 😄", "The classics! 😄"], ["A cooking show! 🍳", "Yum! 😋"]], null),
  th("shows-mystery", "shows", "statement", "I love a good mystery show. 🔍", [["Me too! All those twists! 😮"], ["Too scary for me! 🙈", "Ha, fair! 😄"]], "😮"),
  th("shows-genre", "shows", "question", "Comedy or drama? 🎬", [["Comedy, always! 😂", "Good taste! 😄"], ["Drama, with tissues! 😢", "Ha, same! 😢"], ["A bit of both! 🎭", "Good taste! 😄"]], null),
  th("shows-again", "shows", "question", "A film you could watch again and again? 🎬", [["Too many to name! 😄"], ["Anything with dragons! 🐉", "Dragons, yes! 🐉"], ["The old classics! 🍿", "Great pick! 🍿"]], null),
  // games
  th("games-kind", "games", "question", "Board games or video games? 🎲", [["Board games! 🎲", "Fun! 🎲"], ["Video games! 🎮", "Fun! 🎮"], ["Whatever we play together! 😄", "Deal! 🤝"]], null),
  th("games-puzzle", "games", "statement", "I love a good puzzle game. 🧩", [["Me too! 🧩"], ["I'm hopeless at those! 😅", "I'll teach you! 😄"]], "🤔"),
  th("games-cards", "games", "question", "Cards or chess? 🃏", [["Chess! Slow and calm. 🤔", "Nice pick! 😄"], ["Cards, quick and fun! 🃏", "Nice pick! 😄"], ["Neither, I just watch! 😄", "Ha, fair! 😄"]], null),
  th("games-level", "games", "statement", "I finally beat that hard level! 🎮", [["Way to go! 🏆", "Thanks! 😎"], ["Nice! Teach me how? 🎮", "Sure! Patience, mostly. 😄"]], "🎉"),
  // reading
  th("reading-great", "reading", "statement", "I'm reading a great book. 📚", [["Lucky you! Enjoy it! 😊", "I can't put it down! 📖"], ["What's it about? 🤔", "A long sea voyage! 🌊"]], "📚"),
  th("reading-kind", "reading", "question", "Fiction or true stories? 📚", [["Fiction, all the way! 🐉", "Same here! 📚"], ["True stories! 📰", "Good choice! 📚"], ["A bit of both! 📖", "Same here! 📚"]], null),
  th("reading-finished", "reading", "statement", "I just finished a lovely book. 📕", [["Lend it to me? 📕", "Of course! 😊"], ["Nice! What's next? 📖", "No idea yet! 🤔"]], "😊"),
  th("reading-poems", "reading", "question", "Do you like poems? 📜", [["Short ones, yes! 📜", "Same! 😊"], ["Not really, sorry! 😅", "Ha, fair! 😄"]], null),
  // calm
  th("calm-breathe", "calm", "statement", "Deep breath... all is well. 🧘", [["All is well. 😌"], ["Thanks, I needed that! 🙏", "Any time! 😊"]], "😌"),
  th("calm-step", "calm", "statement", "One step at a time. 🐢", [["Wise words! 🙂"], ["Slow and steady! 🐢"]], "🙂"),
  th("calm-sky", "calm", "question", "Do you ever just watch the sky? 🌌", [["All the time! So calming. 😌", "Same! 🌌"], ["Not enough, honestly! 😅", "Let's do it more! 🙂"]], null),
  th("calm-tea", "calm", "statement", "A warm cup of tea calms me down. 🍵", [["Same here! 🍵"], ["Good idea, I'll have one! 🍵", "Enjoy! 😊"]], "🍵"),
]);

export const INVITES = Object.freeze({
  talk: Object.freeze([
    inv("Hi, {name}! All good? 👋", [["All good, and you? 🙂", "Great, thanks! 😊"], ["Great, thanks! 😊"], ["Doing fine! 👍"]]),
    inv("Hey, {name}! Got a minute? 🙂", [["Sure, what's up? 🙂", "Just saying hi! 😊"], ["Of course! 👍"]]),
    inv("Hey, {name}! Fancy a chat? 💬", [["Sure! 😊"], ["Love to! 🙂"], ["Sure, why not! 😄"]]),
    inv("Hi there! How are you? 👋", [["Good, thanks! And you? 🙂", "Good, thanks! 😊"], ["All good! 👍"]]),
  ]),
  pingpong: Object.freeze([
    inv("Table tennis? 🏓", [["Let's go! 🏓"], ["I'm in! 😄"], ["Sure! 🏓"]]),
    inv("Up for a quick game? 🏓", [["Let's go! 🏓"], ["Right now! 🙌"], ["You bet! 😄"]]),
    inv("Come and play table tennis, {name}! 🏓", [["On my way! 🏃"], ["I'm in! 😄"]]),
  ]),
  challenge: Object.freeze([
    inv("Ready to lose at table tennis, {name}? 😏", [["In your dreams! 😏"], ["We'll see about that! 😄"], ["You're on! 🏓"]]),
  ]),
  farewell: Object.freeze([
    inv("Nice chat! 😊", [["Likewise! 🙂"], ["Talk soon! 👋"]]),
    inv("Good talking to you! 👋", [["You too! 😊"], ["Same here! 🙂"]]),
  ]),
  greet: Object.freeze({
    morning: inv("Good morning, {name}! 🌞", [["Morning! 🌞"], ["Good morning to you too! 😊"]]),
    afternoon: inv("Good afternoon, {name}! 🙂", [["Good afternoon! 😊"], ["Hi! Good afternoon to you too! 🙂"]]),
    evening: inv("Good evening, {name}! 🌙", [["Good evening! 🌙"], ["Evening! 😊"]]),
  }),
});

/** @type {Readonly<Record<string, Pool>>} */
export const POOLS = Object.freeze({
  point: Object.freeze(["Point! 🏓", "Take that! 😎", "Off the edge! 😏", "Smash! 💥", "Return that one! 😄"]),
  pointAgainst: Object.freeze(["Lucky shot! 😤", "Nice shot! 👏", "Good one! 👍", "Hmm, not bad! 🤔"]),
  cheer: Object.freeze(["Nice! 👏", "Go, {name}! 📣", "Whoa! 😮", "What a shot! ⭐"]),
  final: Object.freeze(["{a} to {b}! 🏆", "I won {a} to {b}! 🏆", "Good game! {a} to {b}! 🏆"]),
  lose: Object.freeze(["That one did not count! 😤", "Lucky you... 😒", "Fine, fine... 😅", "Good game! 🤝"]),
  walkover: Object.freeze(["I win by walkover! 😅"]),
  called: Object.freeze(["Oops, I'm needed! 🏃", "Off I go! 🏃", "Got to go, see you! 👋", "Duty calls! 🏃"]),
  watch: Object.freeze(["I'll cheer you on! 📣", "I'll watch! 🙂"]),
  bye: Object.freeze(["See you! 👋", "Good luck! 🍀", "Catch you later! 👋"]),
});

/** The emotes of the gatherings (section 3). */
export const EMOTES = Object.freeze({ laugh: "😂", star: "⭐", clap: "👏", trophy: "🏆", surprise: "😮", heart: "💛" });
/** The emotes of the solo activities (section 3). */
export const SOLO_EMOTES = Object.freeze({ coffee: "☕", nap: "💤", music: "🎵", idea: "💡" });


/**
 * @typedef {{ name?: string, a?: number | string, b?: number | string }} LineVars
 */

/**
 * Fill the fields of a line. With no value for a field the line is dropped (null).
 * @param {string} line @param {LineVars} vars
 * @returns {string | null}
 */
export function fill(line, vars) {
  let ok = true;
  const out = line.replace(/\{(name|a|b)\}/g, (_, k) => {
    const v = /** @type {Record<string, string | number | undefined>} */ (vars)[k];
    if (v === undefined || v === "") {
      ok = false;
      return "";
    }
    return String(v);
  });
  return ok ? out : null;
}

/**
 * Draw a line of a pool (avoiding `avoid` and the lines that cannot be filled).
 * @param {Pool} pool @param {() => number} rng @param {LineVars} [vars] @param {string | null} [avoid]
 * @returns {string}
 */
export function pick(pool, rng, vars = {}, avoid = null) {
  const n = pool.length;
  const start = Math.floor(rng() * n);
  /** @type {string | null} */
  let fallback = null;
  for (let i = 0; i < n; i++) {
    const s = fill(pool[(start + i) % n], vars);
    if (s === null) continue;
    if (s !== avoid) return s;
    fallback = fallback ?? s;
  }
  return fallback ?? pool.find((l) => !/\{\w+\}/.test(l)) ?? "...";
}

/**
 * Draw a thread whose id is not in `avoid`.
 * @param {readonly Thread[]} threads @param {() => number} rng @param {Set<string>} avoid
 * @returns {Thread | null}
 */
export function pickThread(threads, rng, avoid) {
  const free = threads.filter((t) => !avoid.has(t.id));
  return free.length ? free[Math.floor(rng() * free.length)] : null;
}

/**
 * The greeting of an hour of the viewer's clock (0 to 23), or null: morning from 5 to 11, afternoon from 12 to 17, evening from 18 to 22.
 * @param {number | null} hour
 * @returns {"morning" | "afternoon" | "evening" | null}
 */
export function greetingOf(hour) {
  if (hour === null || !Number.isFinite(hour)) return null;
  if (hour >= 5 && hour <= 11) return "morning";
  if (hour >= 12 && hour <= 17) return "afternoon";
  if (hour >= 18 && hour <= 22) return "evening";
  return null;
}
