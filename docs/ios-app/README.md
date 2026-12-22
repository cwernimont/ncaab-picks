# The Quant for iPhone: plan

Status: proposed 2026-12-22. Nothing is built. The owner's decisions are at the end.

![Three screens: the alert, Tonight, and Record](mockup.jpg)

## Why an app

Our best rules bet DraftKings' opener, usually in the evening before the game, and the edge fades within hours. With a quarter of the line move gone, the luck
rules are about break-even (`lab/findings/2026-12-22-clv-value.md`). The website can't tap you on the shoulder.

So the app has one job: **get you to a good bet while its price is still there, and record the price you really got.** The second half is new evidence. Paper bets
assume we get the quote we saw. Only your own fills can show whether that is true.

## What it does

| Screen | What it answers |
|---|---|
| **Alert** | What just posted, at what number and price, and which rule wants it. |
| **Tonight** | Which bets are open, is the price still there, how long until tip. One tap for "I took it", with your line and price. |
| **Record** | How each rule is doing, losers included, and how far it is from being trusted. Your prices against ours. |
| **Games** | Every game: our line, DraftKings' line, how it moved, the live score. |
| **Lab** | What we tested and what we learned, in plain words. |
| **Widget and Live Activity** | Open bets and next tip on the Lock Screen. A live score while your bet plays. |

Left out on purpose: placing bets, accounts, a chat feed, and copying every tab of the website.

## How it works

```
desk (GitHub) ── writes a bet ──► store ──► site publishes ──► app.json ──► the app reads it
      └── sends the alert ──► Apple's push service ──► your phone
```

- **Native SwiftUI, in its own repository.** Apple rejects apps that are a repackaged website (guideline 4.2), and widgets and Live Activities need native code.
- **No server to run.** The app reads one small new file, `app.json`, from the sites we already publish: tonight's bets, results and rule progress for both sports.
  Three days of college bets are 13 KB compressed. The shape goes in `docs/CONTRACTS.md`.
- **Alerts come straight from the desk.** Apple documents sending a push with `openssl` and `curl`, which the desk's machine has. While you are the only user, your phone's
  address is one saved GitHub secret. More users would need a small service to keep addresses.
- **Your fills stay on your phone**, with an export for the lab. Both repositories are public, so your real bets must never be written to them.
- **Builds run on GitHub's Macs.** The usual development machine here is Linux, so every build, test and screenshot runs there. You don't need a Mac.

An alert can't be faster than our own look at the line: every 10 minutes from 6 PM to midnight ET, every 15 otherwise. If alerts prove useful, looking more often in the evening is
the cheapest improvement.

## App Store or just us?

**Start private, on TestFlight.** Apple's rules (read 2026-12-22, page dated 2026-10-16) don't forbid an app that shows betting information and takes no
money, but three of them make a public release a separate project:

- **5.2.2:** we must be *specifically permitted* to show a third party's data. Our lines and scores come from ESPN's public feed, with no such permission. A public app needs a licensed odds feed (#4).
- **5.1.1(ix):** apps in highly regulated fields, and gambling is named, *should* be submitted by a legal entity, not an individual.
- **1.4.5:** apps should not urge customers toward bets. Alerts have to state facts, not say "bet now".

A private TestFlight app needs Apple's paid membership ($99 a year). Each build works for 90 days, so the build job also has to renew it.

## Phases

| Phase | What you get | Done when |
|---|---|---|
| **0. Prove the hard part** | A bare app on your phone that receives one real alert from the desk. | An alert arrives within 2 minutes of the desk writing a bet. |
| **1. The app that earns its place** | Tonight, Record, alerts for the rules you choose, and "I took it". | Two weeks of use, 95% of alerts within 2 minutes. |
| **2. Delight** | Lock Screen widget, Live Activity, moving line charts, haptics, a proper win moment. | You open it because you like it. |
| **3. Go public, or don't** | Licensed data, a legal entity, more users. | Decided on evidence: a rule has passed the bar **and** your real fills keep its edge. |

Phase 0 comes first because signing and push are the two things that can stop the project. Everything after it is ordinary work.

**Stop rule:** after 50 logged bets, compare your prices with the paper prices. If the gap eats the edge, faster alerts and more frequent looks come before any new feature. If it still does
after that, the app stays a viewer.

## Risks

- **No rule is proven yet.** The app will mostly show paper bets this season, and it says so on every one. Your phone may be quiet: the luck rules have had no on-time bets yet.
- **Alert fatigue.** Alerts are for candidate rules only unless you opt in to more.
- **ESPN's feed can change or stop.** The app only reads our file, so a fix never needs a new build.
- **Secrets.** The signing and push keys live in GitHub Actions secrets, never in the code.

## What the owner has to decide or do

1. Join the Apple Developer Program ($99 a year), with your own Apple account. Nobody else can do this step.
2. Private first (recommended), or aim for the App Store from the start.
3. Once the membership is active: create two keys, one for uploading builds and one for push, and save them as GitHub secrets. We will give exact steps.

**If you'd rather not pay yet:** the website can be added to the Home Screen and can receive alerts there on iOS 18.4 and later. It would prove the alerts, but not the widgets, Live Activities or feel.
Most of that work would be thrown away once the native app exists.

## Sources

[App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) ·
[TestFlight](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/) ·
[Developer Program](https://developer.apple.com/programs/) ·
[Sending a push from the command line](https://developer.apple.com/documentation/usernotifications/sending-push-notifications-using-command-line-tools) ·
[Web alerts for Home Screen apps](https://webkit.org/blog/16574/webkit-features-in-safari-18-4/) ·
[GitHub's Mac runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
