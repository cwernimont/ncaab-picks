# The Quant on your phone: plan

The owner chose not to join Apple's Developer Program (2026-12-22). So there is no native app and no App Store. The website itself installs
on the Home Screen, for free, and can send alerts there.

## Why

Our best rules bet DraftKings' opener, usually the evening before, and the edge fades within hours. With a quarter of the line move gone, the luck
rules are about break-even (`lab/findings/2026-12-22-clv-value.md`). The app's one job: **get you to a good bet while its price is still there, and
record the price you really got.**

## What we keep and what we lose

| | Home Screen app (this plan) | Native app ($99 a year) |
|---|---|---|
| Own icon, full screen, tabs at the bottom | yes | yes |
| Alerts | yes, iOS 16.4 and later | yes |
| Updates | every merge, at once | a new build each time |
| Lock Screen widget, Live Activity | **no** | yes |

## Phases

1. **Install (done 2026-12-22).** `web/app.webmanifest`, icons, a bottom tab bar when installed, and a redraw when the app wakes to newer data. One app covers both sports.
2. **Alerts (#44, built 2026-12-22, waiting for the owner's phone).** A phone alert when a candidate rule makes an opener bet. Done when 95% arrive within 2 minutes of the desk writing the bet, over two weeks.
3. **"I took it" (built 2026-12-23).** Log the line and price you really got, from the bet's own card or its matchup page. It stays on your phone, with an export for the lab, because both repositories are public.
   After 50 logged bets, compare with the paper prices. If the gap eats the edge, faster alerts come before any new feature.

## How alerts will work

```
desk saves a bet ──► starts the `alerts` job ──► encrypts the message ──► Apple's web push service ──► your phone
```

- A button in the app asks for permission and shows one code. The owner pastes it into GitHub once, as a secret in each repository. It is what lets the desk reach that phone, so it never goes in the
  code, a log or a chat.
- Sending runs in its own short job, the only place that sees the secret or installs a package (`pywebpush`, because Python's standard library can't encrypt the message). It starts
  after the bet is saved, so a failed alert can't cost a bet, and a new code works at once instead of at the desk's next restart. The price is a job start, well under a minute.
- An alert waits an hour at most for a phone that is off. After that the price is probably gone.
- Candidate rules only, unless the owner asks for more. Alerts state facts and say "paper bet" until a rule is live.
- An alert can't beat our own look at the line: every 3 minutes from 3 PM to 2 AM ET, every 15 otherwise. It can't beat ESPN either, which refreshes DraftKings' prices about every
  15 minutes (`lab/findings/2026-12-30-number-life.md`). A number can be gone at DraftKings before we see it.

## Risks

- iOS can drop a phone's subscription. The `alerts` job then fails and says to make a new code, and the app offers the button again. If a push service
  keeps accepting alerts that never arrive, the app says so after two missed in a row.
- WebKit has an open report of taps on alerts failing in installed apps (iOS 18.7). The alert's own text must be enough to act on.
- No rule is proven yet. The luck rules have had no on-time bets, so alerts may be rare.

## Sources

[Web push for Home Screen apps](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/) ·
[Safari 16.4](https://webkit.org/blog/13966/webkit-features-in-safari-16-4/) ·
[Apple Developer Program](https://developer.apple.com/programs/) ·
[pywebpush](https://github.com/web-push-libs/pywebpush)
