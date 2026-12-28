# Getting started

You need:

- Home Assistant 2026.10 or newer, with [HACS](https://hacs.xyz).
- A running [SuperMealPlanner](https://github.com/GeiserX/SuperMealPlanner) with its bot, which Home Assistant can reach.
- A device with a microphone that works with Home Assistant's voice assistant.
  For an Android phone on an HDMI screen, see [A kitchen screen with Samsung DeX](samsung-dex.md).

## 1. Install

1. In Home Assistant, open **HACS**. In the menu at the top right, choose **Custom repositories**.
2. Add `https://github.com/GeiserX/SuperMealPlanner-Kitchen` with the type **Integration**.
3. Open **SuperMealPlanner Kitchen** in HACS and choose **Download**.
4. Restart Home Assistant.

## 2. Pair

1. In your private chat with the SuperMealPlanner bot, send `/pair` (`/vincular` in Spanish).
   It answers with six digits, good for ten minutes and one use.
2. In Home Assistant, open **Settings > Devices & services > Add integration** and choose **SuperMealPlanner Kitchen**.
3. Enter the server's address as Home Assistant reaches it, for example `http://supermealplanner:8080`, and the six digits.

The kitchen asks the chef as the person who sent `/pair`. The questions and answers appear in Telegram,
as with any spoken question to the bot: in the household's group, or in that person's private chat when there is no
group or `bot.voice_to_group` is off.

## 3. Set up the voice assistant

Open **Settings > Voice assistants > Add assistant**:

| Setting | Value |
|---|---|
| Language | English or Spanish |
| Conversation agent | **SuperMealPlanner Kitchen** |
| Prefer handling commands locally | **Off**. When it is on, Home Assistant takes "next" for the next song. |
| Speech-to-text | Any. Pick one that is good in your language. |
| Text-to-speech | Any. One that streams, such as Piper, can say "One moment" while the chef thinks. |

Then choose this assistant on the device in the kitchen.

Timers need a device that supports Home Assistant's voice timers. The timer rings on the device that heard you.

## 4. Open the panel

**Kitchen** is now in the sidebar. Its address is `/supermealplanner-kitchen`. Set it as the start page of the kiosk app.

Say the wake word and "what's for dinner?". [Usage](usage.md) has every command.

## After an update

Restart Home Assistant, then reload the page on the kitchen screen. A page that stays open keeps the old panel.

## When something is wrong

- **"SuperMealPlanner has to be paired again"**: the device was removed with `/devices` in the bot.
  Home Assistant asks you to sign in again under **Devices & services**. Send `/pair` again and enter the new code there.
- **"Offline" on the screen**: Home Assistant cannot reach the server. The last data stays on screen,
  an open recipe still works, and it tries again every five minutes.
- **"I can't reach the chef right now"** while the menu works: the bot is not running, or the person who
  paired has no Telegram user in the bot's settings.

To remove it, delete the integration in **Devices & services**, then remove the device with `/devices` in the bot.
