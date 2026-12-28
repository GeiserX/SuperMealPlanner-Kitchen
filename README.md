<h1 align="center">SuperMealPlanner Kitchen</h1>

<p align="center">
  <a href="https://github.com/GeiserX/SuperMealPlanner-Kitchen/releases"><img src="https://img.shields.io/github/v/release/GeiserX/SuperMealPlanner-Kitchen?style=flat-square" alt="Release"></a>
  <a href="https://github.com/GeiserX/SuperMealPlanner-Kitchen/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/GeiserX/SuperMealPlanner-Kitchen/ci.yml?style=flat-square&label=CI" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/GeiserX/SuperMealPlanner-Kitchen?style=flat-square" alt="License"></a>
</p>

SuperMealPlanner Kitchen is a Home Assistant integration that turns a screen in your kitchen into a voice-controlled cooking display. It is for households that plan their food with [SuperMealPlanner](https://github.com/GeiserX/SuperMealPlanner) and cook with wet hands: say the wake word, ask, and the screen shows the answer and says it.

<img src="docs/images/cook.webp" alt="A dark kitchen screen that shows step 3 of 6 of a risotto in large letters, with the ingredient amounts beside it" width="100%">

It is new. The tests run against Home Assistant, but nobody has used it on a real kitchen screen yet.

## Features

- One cooking step at a time, in letters you can read from across the kitchen, with the amounts beside it.
- The next meal, each person's portion and today's tasks when nobody is cooking.
- "Next", "back", "repeat", "step 3" and "what's for dinner?" are answered at once, without AI.
- Any other question goes to the SuperMealPlanner chef. The screen shows it straight away, and then the answer.
- Timers by voice, run by Home Assistant.
- English and Spanish.
- No extra server: it runs inside Home Assistant, behind its login, and your SuperMealPlanner token never reaches the browser.

## Quick start

You need Home Assistant 2026.10 or newer with [HACS](https://hacs.xyz), and a running SuperMealPlanner.

1. In HACS, open **Custom repositories** and add `https://github.com/GeiserX/SuperMealPlanner-Kitchen` as an **Integration**. Download it and restart Home Assistant.
2. Send `/pair` to your SuperMealPlanner bot in a private chat.
3. In **Settings > Devices & services**, add **SuperMealPlanner Kitchen** with the server's address and the six digits.

**Kitchen** appears in the sidebar. To talk to it, [set up the voice assistant](docs/getting-started.md#3-set-up-the-voice-assistant).

## Documentation

- [Getting started](docs/getting-started.md): install, pair, voice assistant, problems
- [Usage](docs/usage.md): everything you can say
- [How it works](docs/how-it-works.md): the parts, the websocket messages and what answers what
- [A kitchen screen with Samsung DeX](docs/samsung-dex.md): a phone, an HDMI screen and a wake word

## Useful tools & discounts

These pair well with a voice-controlled kitchen screen:

- **[Seeed Studio](https://www.seeedstudio.com/?ref=z9chjIn)** — Home Assistant Green and single-board computers, to run Home Assistant at home.
- **[CashPilot](https://github.com/GeiserX/CashPilot)** — another project by the same author: a self-hosted dashboard that puts idle homelab hardware to work.
- More tools and discounts across GeiserX projects: **[geiserx.github.io/referrals](https://geiserx.github.io/referrals/)**.

<sub>Some links above may be affiliate links — if you use them, the author may earn a small commission at no extra cost to you, which helps keep this project maintained. Direct support: [GitHub Sponsors](https://github.com/sponsors/geiserx) · [Buy Me a Coffee](https://www.buymeacoffee.com/geiser).</sub>

## License

[MIT](LICENSE)
