# A kitchen screen with Samsung DeX

**Untested on hardware.** [Kiosk Satellite](https://github.com/jxlarrea/kiosk-satellite) documents
Android voice control. Its docs do not say how well the app runs inside DeX.
Test both DeX and screen mirroring before mounting the screen.

## Connect the screen

Use a Galaxy phone that supports wired DeX, a USB-C adapter with HDMI and charging,
a charger and an HDMI cable. Choose a screen with speakers that wakes when the HDMI signal returns.

1. Connect the charger and screen to the adapter, then plug it into the phone.
2. In [Samsung DeX](https://insights.samsung.com/2024/08/26/the-beginners-guide-to-samsung-dex-13/),
   open Kiosk Satellite on the external screen and maximize it.
   If the window stays on the phone, switch to screen mirroring and turn the phone sideways.
3. Sign in to Home Assistant in the kiosk. Open the Kitchen panel and use its address as the start URL.
4. In [DeX Quick Settings](https://www.samsung.com/nz/support/mobile-devices/can-i-set-it-to-play-sound-through-the-tv-when-connecting-to-the-dex-via-hdmi-cable/),
   choose **Audio output** then **Display device**. Check the volume on the screen.

## Set up Kiosk Satellite

1. Open **Settings > ESPHome** and turn on the server.
   In **Settings > Voice Satellite**, turn on **Enable Voice Satellite** and grant microphone access.
2. In Home Assistant, add the discovered kiosk under **Settings > Devices & services**.
   In [Voice Satellite](https://kiosksatellite.com/docs/voice-satellite/#set-up), choose the **Assistant** that uses SuperMealPlanner Kitchen.
   Pick a **Wake word** and check that the status reads **Listening**.
3. Set [Play sounds on](https://kiosksatellite.com/docs/voice-satellite/#play-sounds-on-a-media-player) to this kiosk.
   Turn on [Keep listening in the background](https://kiosksatellite.com/docs/voice-satellite/#settings).
4. In [Settings > Device > Kiosk Satellite Service](https://kiosksatellite.com/docs/permissions/#the-kiosk-satellite-service),
   check **Unrestricted battery** and **Notifications**. Leave [Battery Saver Mode](https://kiosksatellite.com/docs/battery-saver/#settings-reference)
   off. Its **Audio lock** option can stop the microphone when the screen goes dark.
5. Turn on [Keep screen on](https://kiosksatellite.com/docs/screen/) under **Settings > Screen & Audio > Screen**.
   Enable [Screensaver](https://kiosksatellite.com/docs/screensavers/#setup) and set **Idle timeout (seconds)**.
   To test sleep, set [Turn screen off after](https://kiosksatellite.com/docs/screensavers/#turning-the-screen-off) above zero.
   This requires **Device admin**. A secure lock screen can still require an unlock.
   The [wake word](https://kiosksatellite.com/docs/screensavers/#starting-and-dismissing) dismisses the app's screensaver.
   Check separately that the HDMI screen wakes.
6. Under [Settings > Kiosk Mode](https://kiosksatellite.com/docs/kiosk/#kiosk-mode), enable **Start on boot**.
   Android 10 and later require **Display over other apps** for this.

## Test without touching the phone

Record a pass only if the entire condition holds. Mark any other result as a failure.

| Test | Pass condition | DeX | Mirroring |
| --- | --- | --- | --- |
| Leave the display asleep for an hour, then say the wake word. | The kiosk listens on the first attempt. | Untested | Untested |
| Ask for dinner while the HDMI screen sleeps. | The screen wakes and shows the panel without an unlock. | Untested | Untested |
| Listen to the first reply after sleep. | The screen speakers play the whole reply, including the first word. | Untested | Untested |
| Run the extractor hood and ask for the next step. | The panel advances exactly once. | Untested | Untested |
| Disconnect power to the screen and adapter, then restore it. | The panel returns, the phone charges and voice control works without a tap. | Untested | Untested |
