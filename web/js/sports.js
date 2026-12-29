// The Quant's sport desks: one dashboard, a toggle in the header, each sport's data from its own
// desk. This file is shared core: keep it identical in every desk's web/ (QUANT.md, "One page").
//
// Every desk publishes its site at https://<owner>.github.io/<repo>/ with its data in data/.
// The page knows which desk served it from its own data/meta.json (`sport`); every other sport's
// data is read from the sibling path ../<repo>/data/, the same origin on GitHub Pages, so one page
// shows every sport. Served locally (python -m http.server -d site), only the home sport loads and
// the others show how to reach them.
//
// `league`: what a team's percentile is "among" in labels; `minutes`: regulation length (pace).
// `short`: how a team is written on the page when its full name is long (`D.fullName` gives it back).
// `espn`: its league on ESPN's public scoreboard, for live scores (js/score.js).
export const SPORTS = [
  { id: "ncaab", label: "NCAAB", name: "College basketball", repo: "ncaab-picks", league: "D1", minutes: 40, espn: "mens-college-basketball", espnQuery: "&groups=50&limit=500" },
  { id: "nba", label: "NBA", name: "NBA", repo: "nba-picks", league: "NBA", minutes: 48, espn: "nba", short: (team) => (/Trail Blazers$/.test(team) ? "Trail Blazers" : team.split(" ").at(-1)) },
];

export const byId = (id) => SPORTS.find((s) => s.id === id) || null;

// Where a sport's JSON lives, seen from the page the home desk served.
export function dataBase(sport, home) {
  return sport.id === home ? "data/" : `../${sport.repo}/data/`;
}

// The desk that served this page: data/meta.json `sport`, else NCAAB (the first desk, whose
// older exports carry no `sport` key).
export function homeSport(meta) {
  return (meta && meta.sport && byId(meta.sport.id || meta.sport)) ? (meta.sport.id || meta.sport) : "ncaab";
}
