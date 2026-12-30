# Site division

You make everything the other divisions produce readable at a glance, on a phone too.

**Owns:** `web/` (static dashboard: HTML, CSS, ES modules, no build step, no libraries)
and `quant/site/export.py` (writes `site/data/*.json`).
**Consumes:** snapshots, ledger, ratings, research report (shapes in `docs/CONTRACTS.md`).
**Deploys:** GitHub Pages via `.github/workflows/deploy.yml` (owned by Data & Platform), after each hourly full run and on every merge to main. The page's day turns over at 4 AM ET, not midnight; until the 10:07 AM run its games are marked `first_look` (last night's ratings).

**`web/` is shared core of The Quant** (`QUANT.md`): the same files ship in every desk's
repository, so one page serves every sport. Change it in both `nba-picks` and `ncaab-picks`
in step (label `quant`); never fork it per sport. Sport differences are data, not code:
`meta.json` names the sport, `js/sports.js` lists the desks, and views branch on `D.sport`.

## One page, every sport
- The toggle in the header (`#sports`) switches desks without leaving the page. The page's own
  desk loads from `data/`; another desk loads from `../<repo>/data/`, which is the same origin
  on GitHub Pages (`cwernimont.github.io/<repo>/`). Each desk's data is cached once loaded.
- The chosen sport rides in the hash (`#today?sport=nba`) so links keep it, else
  the address opens its own desk. No visit changes where the next one starts.
- A desk whose data can't load (not deployed, private repo without Pages) shows a short
  "not published" view instead of breaking the page.
- Adding a sport: an entry in `js/sports.js` and in `SPORTS` (`quant/config.py`) in every desk.

## Layout
- `js/app.js`: loads each sport's JSON, hash router (`#tab?key=value&sport=id`, so any view is linkable), sport toggle
- The menu bar is the owner's pick: a floating glass bar with every tab in a row, and on a phone the first four (Today, Paper trades, Matchup, Teams)
  and More in a floating bar at the bottom, words only. Scoreboard (`sharp`) is fifth, so it is first under More. Don't restyle it unasked. Old `#paper?rule=` links open the Scoreboard
- `app.webmanifest`, `icons/`: make the site installable on a phone's Home Screen, where the page redraws when it wakes to newer data (end of `main()` in `js/app.js`)
- `js/alerts.js`, `sw.js`: phone alerts. The first makes the owner's setup code (More, Phone alerts), the second shows an alert and opens its page.
  `sw.js` keeps no copy of the site: keep it that way, or a merge stops reaching phones at once. It does note which alerts arrived, and
  `missedAlerts()` compares that with the bets that should have sent one: two missed in a row put a notice on Today and Paper trades
- `js/mine.js`: "I took it", the line and price the owner really got on a followed bet, against the desk's. Saved in `localStorage`
  (`quant.mine`) for both sports, never sent anywhere; "Copy for the lab" puts it on the clipboard as CSV
- `js/sports.js`: the desks (id, label, league word, game minutes, repo) and where each one's data lives
- `js/views/*.js`: one file per tab; `drill.js` is the shared drill-down and sortable table
- `js/preview.js`: the game preview, a sheet over Today that renders Matchup for one game (`peek`). It
  adds a history entry at the same address (`history.state.peek`), so Back closes it and coming back
  reopens it. The sheet is the back of the square: one half turn opens it and one closes it (`flight` in `js/motion.js`). Anything appended to `body` that must show above it uses `popover="manual"` (tooltips, terms)
- `js/pull.js`: pulling that sheet down to close it, from anywhere on it. At the top of its content it follows the
  finger. A sideways swipe turns to the next or previous game, except on a chart, on anything that scrolls sideways and from the
  screen's edge. Scrolled down, only a hard swipe that runs to the bottom of the screen closes it (`HARD`), so a flick back up
  the page still scrolls
- `js/fresh.js`: keeping an open app current. Pulling the page down updates it, only in the Home Screen app (a browser has its own); every three minutes
  on screen it asks whether the desk has published and offers "New numbers", never moving the page by itself. New data is swapped in only once all of
  it has arrived. A file that couldn't be read is said so (`D.partial`, `D.offline`): an unread record must never look like an empty one
- NBA teams go by nickname on the page (`short` in `js/sports.js`); `D.fullName(team)` is the whole name, for searches and Teams' heading
- `js/viz/backdrop.js`: the ink sketches in a wide screen's margins (plays, equations, a brain, curves), at 30% in
  `.wing`. Decoration, never data. The equations are the desk's real ones: keep them true. It stops under an open
  dialog, isn't drawn under 1480px, and is a still picture under reduced motion
- `js/advice.js` `betsOn()`: the bet a game shows per market. A candidate rule's paper pick, else our
  lean (0.5+ points off the line), and the page always says which, because a lean is not a bet
- `js/viz/livebars.js`: the total and spread bars at the top of a game, each against its line. Orange
  before the tip; then green while the bet is winning and red while it isn't, always with words. Today's
  squares keep an undecided total orange, since an over is "losing" until late in every game. `betBar()` is the
  small one under each bet with a score, live or final: the desk's own grade once there is one, the early
  answer until then, and for Your bets the line you got
- `js/betlist.js`: the one row every bet list is made of (On the card on Today, and The card, today's bets, Recently
  graded and Your bets in Paper trades). A row opens its game. `rules.js` `stand()` says where a bet stands
- Today's games are squares or a one-line list (`gameSquare`, `gameRow` in `js/views/today.js`, both fed by `reading()`); the
  choice is kept in `localStorage` (`quant.games`). Last night's recap leads until the day's first tip, then goes below the games
- Higher confidence leads Today, Paper trades and the Scoreboard: bets with `confident` set, counted live from `confidence.since`. All its words come from
  `confidenceWords()` in `js/rules.js`: past seasons are always called a look back, and a desk with no `past` says nothing is proven yet
- Paper trades (`views/paper.js`) is what was bet and how it ended. Whether any of it is good is the Scoreboard's job (`views/sharp.js`, `viz/sharp.js`): are we
  sharp, in words from `verdict()`, never worded anywhere else; four charts of every bet against the closing number; rules ranked by what their
  bets were worth after the cut (`ladder`, grades from `bar.sharp` in `js/rules.js` `GRADES`; too few bets stay folded); then the bar and the studies.
  The studies go through `tuck()`: a line each, drawn when opened. On a phone the charts after the first do too. `pulse()` on Today is the same story in one card.
  Anything drawn from under 100 bets says so beside it
- Matchup names the biggest mismatches in words (`mismatches()`: an offense and the defense it faces a third of the league apart),
  then both teams' last games (`js/lately.js`, also on Teams' card). On a phone the curve, the edge rule and the tables wait behind a
  line each (`fold()` in `js/util.js`, built when opened), and Teams puts the picked team above the map. Games
  is `gameRow` by night on a phone (`nights()`), the sortable table on a wide screen
- `js/viz/verdicts.js`: Are the picks good? on the Scoreboard, the evaluator's keep, watch or drop (`VERDICTS` in `js/rules.js` is the only wording), how likely each rule is to pay, and how often such verdicts are wrong. The answer isn't green until a kept rule has 60 live bets
- `js/viz/moves.js`: how the line moved on one game, from `moves.json` (fetched when a game opens), a ring where a paper bet got in
- `js/following.js`: the star that follows a team, kept in `localStorage` (`quant.follow`) and never sent. It moves games up Today and
  opens Teams on the team; it changes no number and no pick
- A desk with no card (`hasCard()`) shows today's test bets on Today instead, a tile each, and says they are a test, not a list to follow
- `js/viz/*.js`: each view's signature graphic. `gapboard` (Today: a ball per game at model minus
  line), `bell` (Matchup: drag the spread), `forest` (Scoreboard: rule ROI with intervals),
  `teammap` (Teams: offense vs defense, tilts into tempo), `recap` (Today: last night in four
  cards), `road` (Scoreboard: candidate rules rolling toward the rim as their bets add up),
  `replay` (Games: the season night by night, each ball rolling from our lean to the final), `luck`
  (Research: a hundred coin-flippers against break-even). Rubric's live ladder is in its view
- `js/views/callit.js`, `js/viz/callit.js`: Call it, a finished game with the score hidden. Drag the
  orange ball to your call, then the final drops onto the line next to our frozen `proj.margin` and
  DraftKings' line, each with how far off it was. The tally (average miss, closest, side of the line)
  and the calls behind it live in the visitor's `localStorage` only; the game in view rides in the hash (`#callit?game=id`)
  so Back reopens a called game. No streaks: it shows how a guess turned out, never a bet
- `js/score.js`: where a game stands. `phase()` is the only definition of next / live / final /
  waiting / off, and every view uses it;
  `played()` wears a live final as a result, marked `early`. `rules.js` `tonight()` is the one count of
  today's paper bets, early finals kept apart from the graded record. `score.js` also reads ESPN's public scoreboard from the visitor's
  browser while games are on (see Rules)
- `js/crest.js`: a team's round badge, from `meta.json`'s `looks`; `js/terms.js`: tap-to-define
  words; `js/jump.js`: the quick finder (`/` or Ctrl/Cmd+K)
- `js/charts.js`: SVG line, bar (+CI whiskers), scatter, histogram, with hover tooltips
- `js/motion.js`: all motion: `onView`/`reveal` (draw when seen), `drop`, `countUp`, `tilt`, `swap` (view transitions),
  `flip` (cards glide to their new places), `flight` (a card turns over into the sheet, and back), `land`, `roll`, `bump`, `turn`, `riffle`
- `js/stats.js`: stat catalogue, percentiles, and JS copies of the Model's projections:
  `edgeProject()` (the live `quant/model/edge.py`, from `model.json`; `model.json`'s `sport`
  picks the NBA or NCAAB formula) and `project()` (the efficiency model, the fallback)
- `css/app.css`: tokens at the top, each a `light-dark()` pair. The theme follows the system or the
  header switch; canvas drawings are redrawn when it changes
- `fonts/archivo.woff2`: Archivo (OFL), self-hosted; width and weight axes

## Rules
- Easy to take in: the answer first, then a few numbers, then one chart. One short line under a title at most; how to read it goes behind the "i"
  (`info()` in `js/terms.js`, or a `[short, long]` subtitle for `card` and `stage`). A study waits behind `tuck()`. A bet row says the bet, its game and
  how it stands; the rule and the line moves are on the game's page (`viz/moves.js`). On a phone a square drops its table of lines
- Data text goes through `textContent` (the `h()` helper), never `innerHTML`.
- Color says one thing first: **green won, red lost, an orange basketball hasn't happened yet** (`--good`, `--bad`,
  `--ball`; `verdict()` and `outcomeColor()` in `viz/gapboard.js`). A result also carries a ✓, a ✕, a sign or a word, because the
  green and red alone are close for color-blind readers. Away team is blue and home is orange on Matchup, where both are
  projections. Spread and total are told apart by words, not color; two lines on one chart are blue and gray. A paper pick is ringed
  in ink. Use `var(--x)`, never a hex, and re-run the color checks when a step changes.
- The look is Liquid Glass, and the owner wants it kept: panes (`--pane`) over a soft tinted backdrop (`body::before`), and floating glass that blurs
  what scrolls under it (`--glass`, `--blur`: menu bar, menus, tips, the game sheet). Titles and big numbers are heavy condensed Archivo (`--wide`).
  Reduced transparency and higher contrast settings turn every layer solid. The blur sits on `.topbar-inner::before`, because a blurred parent would
  trap the tab bar and the menu. Text that covers other text (tips, menus) uses `--glass-thick`. No glass effects on the data marks themselves.
  Team colors appear only on crests and the Teams map.
- Live scores from ESPN are for show. Nothing is graded, saved or counted from them; results come
  only from our own export. The page must read well without them: ESPN refuses automated browsers
  (so headless tests must stub it), and after three failures in a row the page stops asking.
- Joy comes from the basketball and from being shown how a guess turned out, never from pushing a
  bet: no streaks, no urgency, no confetti for money, and losses are shown as plainly as wins.
- Filters sit in one row above what they scope and scope everything below them.
- Motion explains or welcomes, never hides: content is readable without it, and every helper is a
  no-op under `prefers-reduced-motion`. New motion goes through `js/motion.js`.
- Paper picks with `late: true` count toward no total on the page; list them with their label.
- A 3D view is an option on top of an exact flat one, never the default.
- Every chart has an empty state; the first weeks of a season are mostly empty.
- `stats.js` `edgeProject()` must match `quant/model/edge.py` `project` (to 0.01 points on a
  real slate: `python -m quant.site.parity` after an export) and `project()` must match
  `quant/model/core.py`. Matchup shows a slate game's frozen `proj` first and always labels
  which model made the number. If Model changes the formula, they'll open a `div:site` issue; if you notice drift, open a `div:model` one.
- Check changes in a browser at desktop and 390px widths, light and dark, with both sports.
- CI opens every tab, sheet and "no data" case in a browser before a merge (`tests/test_pages.py`, how to run it is at its top). It finds what breaks, not what looks bad (the job attaches a picture of every tab to its run: look at them),
  so still look. When a view reads a new export key, cut the saved data again (`tests/pages/cut.py`). A page bug that reached the phone gets its case there.

Open work: issues labeled `div:site`.
