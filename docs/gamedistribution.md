# Pepper Plank: GameDistribution Notes

Game: Pepper Plank. Category: Adventure. Slug: pepper-plank.
Project: ~/workspace/defold/projects/pepper-plank/
Built with Defold 1.14.0, HTML5 platform wasm-web, release, archived.

## The game

A Basque family queues on a rooftop to cross a gap to the house door,
carrying strings of red peppers, before a storm arrives. You lay ONE
of 3 planks for the member at the front of the queue. Every crossing
wears the plank down by that member's weight. If a plank's remaining
strength is less than the member's weight it breaks mid-crossing: the
member drops safely onto a striped awning below, climbs back to the
end of the queue, and that plank is gone. Tap any queued member to
bring them to the front (heavy members first while planks are strong,
light members later on worn planks). A big ceiling fan under the
pergola blows the storm back (+8 seconds) but wears out: limited
uses per level (3 early, 1 late), shown as gold fan pips.

Members: cat 1, kid 2, cousin 2, grandma 3, grandpa 4, mum 4,
aunt 4, dad 5, uncle 6; a pepper string is +1 weight and +50 points
if delivered. Win: everyone across before the storm timer ends.
Lose: timer expires, or all planks broken with members still queued.
Score: +100 per member, +50 per pepper string, seconds left x 2,
+150 no-break bonus. Missions rotate: break no planks, deliver every
pepper string, finish with 15s or more left, use the fan at most
once. 12 levels (4 to 9 members, tighter planks, shorter timers,
fewer fan uses) plus endless mode (solvable generated waves, 3 fails
end the run, NEW RUN). Saved progress, level select, star ratings.

Controls: tap member to bring to front, tap plank card to select,
tap SEND ACROSS (or Enter) to cross, tap the fan or FAN button to
blow the storm back, P pause, M mute, R restart, U-key QA unlock on
title, A-key autoplay bot. The bot sorts the queue descending by
weight, lays the plank with the smallest sufficient remaining
strength (best fit), and uses the fan only under 12s.

## GD SDK

- The gamedistribution/ folder is vendored verbatim from kitewash.
- game.project has [library] include_dirs = gamedistribution and the
  URL dependency line removed. game_id = PLACEHOLDER.
- Wiring: pre-roll ad on the first Play tap, interstitial on Next
  after a level is complete. SDK_GAME_PAUSE mutes audio, pauses the
  game, and blocks input. SDK_GAME_START or CONTENT_RESUME_REQUESTED
  resumes. SDK_ERROR, AD_ERROR, and AD_SDK_CANCELED resume if the
  game was paused by an ad. show_play resets user_paused (stale pause
  flag fix). All gdsdk calls are pcall-guarded in main/gd_ads.lua.
- Verified live: window.gdsdk object, GD_OPTIONS gameId PLACEHOLDER,
  GD_DEFOLD.onEvent function, and SDK_READY in the console logs
  (SDK version 1.43.63).

## Build command (from the project dir)

export JAVA_TOOL_OPTIONS="-Djava.net.preferIPv4Stack=true -Djavax.net.ssl.trustStore=$HOME/workspace/tools/egress-truststore.jks -Djavax.net.ssl.trustStorePassword=changeit -Dhttp.proxyHost=127.0.0.1 -Dhttp.proxyPort=3129 -Dhttps.proxyHost=127.0.0.1 -Dhttps.proxyPort=3129 -Dhttp.nonProxyHosts=localhost|127.0.0.1"
~/workspace/defold/run-bob.sh --build-server http://127.0.0.1:8080 --platform wasm-web --variant release --archive --bundle-output dist/html5 resolve build bundle

Bundle: dist/html5/Pepper Plank/ (7683167 bytes). Bob exit 0.
Zip: dist/gd-upload/Pepper-Plank-gd-upload.zip (3647560 bytes,
12 entries, index.html at zip root, testzip clean).

## Verify results

- Level winnability was validated before building with the Python
  mirror in tools/gen_levels.py: the bot (descending queue, best-fit
  plank, fan only under 12s) wins all 12 levels with 0 breaks and
  every mission met in sim. Star thresholds are 92/75% of the mirror
  score. Edit tools/gen_levels.py and re-run it; never hand-edit
  main/levels.lua.
- verify/sweep_levels.js, run 1 (Dec 11, 2026): 12/12 levels won by
  autoplay, 12/12 scores within 5% of the mirror, all 3 stars, all
  missions complete, 0 breaks on every level. Live scores against
  mirror: L1 696/696, L2 798/794, L3 842/840, L4 892/886,
  L5 936/934, L6 1032/1030, L7 1030/1026, L8 1126/1124,
  L9 1176/1170, L10 1274/1268, L11 1316/1312, L12 1358/1362.
  Results in verify/sweep_results.json.
- verify/verify.js, run 3 (Dec 11, 2026): 49/49 checks PASS, exit 0.
  Battery: SDK 4/4, title, how-to, U unlock,
  click-driven reorder, plank select, SEND wearing a plank by the
  exact member weight with pepper bonus, storm-expiry lose plus
  TRY AGAIN, fan +8s with uses decrementing and the worn-out fan
  refusing, pause with timer freeze and mute in play and endless,
  plank break with the member climbing back and the broken plank
  refusing selection, autoplay win, NEXT LEVEL, MENU to title, level
  select both ways, save unlocking the next level in-session,
  endless wave win and NEXT WAVE, endless run ending after 3 failed
  waves plus NEW RUN, no page or console errors beyond favicon 404s
  and GD ad-network noise. Screenshots in verify/.

## Bugs found and fixed

1. Verify fan check threshold (fix cycle 1, harness only): run 1
   scored 48/49 because the check demanded a net +3s after a held
   click that itself eats about 6s of storm time; the game added the
   full +8s (time 59 to 61 net). Threshold corrected to a net
   non-negative change across the click.
2. Cosmetic contrast (fix cycle 2, game rebuild): pepper weight
   badges were dark red on black, the FAN USES label was cream on a
   white wall, and the title tagline sat over the diorama. Badge
   text is now gold, the label ink, the tagline raised and narrowed.
3. Verify error filter (fix cycle 3, harness only): run 2 scored
   48/49 on a GD ad-network request failure to a URL-encoded
   [object Object] path from the IMA SDK origin. The noise filter
   now matches the encoded form too; no game change.

## Known defects and owed tests

- Click-through on a real device is unverified in this VM (headless
  only). Headless clicks do reach Lua: the verify reorder, select,
  send, break and fan checks are all click-driven and pass.
- Cross-reload save persistence over file:// is a known platform
  artifact. In-session save is verified: winning L1 unlocks L2, and
  the L2 level-select tile loads.
- The GD portal upload itself is not done (owner go-ahead needed).
- A plank worn to exactly 0 strength by a successful crossing shows
  as BROKEN on its card even though it never snapped; it is spent
  either way and cannot be selected.

## Infra notes

- Egress proxies: the 3129 forwarder and the 8080 extender reverse
  proxy must be running for bob builds and for the browser to fetch
  the GD SDK script. Both were up on Dec 11 and the GD SDK returned
  200 via 3129 before building. Restart with:
  setsid nohup python3 ~/workspace/tools/egress-proxy-forward.py >/tmp/egress-fwd.log 2>&1 &
  setsid nohup python3 ~/workspace/tools/extender-reverse-proxy.py >/tmp/extender-rproxy.log 2>&1 &
  and serve the bundle with python3 -m http.server 8909 from inside
  dist/html5/Pepper Plank/. Confirm the 8909 server is serving this
  game (index.html names PepperPlank) before trusting verify results.
  Load via file://.../verify/redirect.html, which navigates to
  http://localhost:8909/index.html. The harness skips the manual
  EngineLoader.load() call when location.protocol is not file: a
  second load kills all input.
- The truststore ~/workspace/tools/egress-truststore.jks was used
  as-is; no cert failures.
- Art is PIL-drawn (tools/make_art.py, 20 images), audio is
  numpy-synthesized (tools/synth_audio.py, 11 SFX plus 2 music
  loops). No AI images, text or audio, no copied assets.
