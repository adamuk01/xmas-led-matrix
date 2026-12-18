# Christmas LED matrix

A silly Christmas LED display: two flexible 8x32 WS2812B panels side by side
(64x8, 512 LEDs) driven by an ESP32 running WLED, with animations written in
Python. Santa's sleigh, snowmen, a snowball fight, a penguin and skater,
baubles, a flaming Christmas pudding and more, with Merry Christmas in 15 languages.

![Preview of some of the scenes](docs/preview.gif)

It works with no hardware at all: a browser simulator shows exactly what the
display will do, and the same frames can be streamed to the real matrix.

```
effects (numpy)  ->  show / playlist  ->  brightness  ->  browser simulator
                                                      ->  WLED over DDP (UDP)
```

* **Building the hardware:** [docs/parts-list.md](docs/parts-list.md) (what was
  bought) and [docs/build-notes.md](docs/build-notes.md) (power, wiring,
  mounting, WLED settings, and fixing the orientation).
* **The software:** this page.

## Quick start (any Linux box, VM or Pi)

```bash
cd xmas-led-matrix
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m ledmatrix
```

Open <http://127.0.0.1:8080/>. You get the simulated matrix, a button per
effect, an auto-playlist switch, a brightness slider, a "scrolling message"
box and a power button. Run `python -m ledmatrix --list` to see the effects.

On a headless VM, `pip install pillow` and render a GIF instead:
`python -m ledmatrix --gif preview.gif --seconds 20`.

Run the tests with `python -m unittest`.

## Streaming to the real matrix

The command that works on the build described in `docs/`:

```bash
python -m ledmatrix --wled 192.168.1.102 --physical --start br --brightness 0.4
python -m ledmatrix --wled 192.168.1.102 --physical --start br --no-sim   # real matrix only
```

Phase 2 (four panels, 64 x 16, two outputs, 1024 LEDs) uses:

```bash
python -m ledmatrix --wled 192.168.1.157 --width 64 --height 16 --panel-height 8 --physical --start bl,br --brightness 0.4
```

The scenes were drawn for 8 rows. On a taller display they are enlarged (2x on 64 x 16)
with a smoothing pixel-art scaler, and the speech text in the scenes is stretched
vertically only, so it still fits the width. Add `--scale 1` to draw the sprites at
their original size instead.

Set WLED's maximum current to about 12000 mA for four panels (the default
850 mA makes streamed frames look blank), and make sure its 2D configuration is
a plain strip.

Use your own controller's address. Frames go out as DDP packets (UDP port 4048),
30 per second by default. WLED needs UDP realtime receiving on, which it is by
default.

There are two ways to deal with the wiring order of the LEDs:

* **`--physical` (used here):** this program works out the zig-zag order and
  WLED stays a plain 1D strip of 512 LEDs. Describe the wiring with
  `--wiring columns|rows`, `--start tl|tr|bl|br` (the corner where LED 0 is, as
  you look at the display; one corner per panel row, top to bottom, with a comma
  list such as `bl,br`), `--no-serpentine` and `--rotate-odd-panels`.
* **Without `--physical`:** the program sends plain left-to-right, top-to-bottom
  pixels and WLED's own 2D matrix settings do the translation. Set one 64 x 8
  matrix in WLED to match the wiring. Do not combine this with `--physical`.

See [docs/build-notes.md](docs/build-notes.md) for the WLED settings, the wiring
map and a table of symptoms for the orientation test.

### Check the orientation first

```bash
python -m ledmatrix --wled 192.168.1.102 --physical --start br --effect test --brightness 0.2
```

You should see **red top-left, green top-right, blue bottom-left, white
bottom-right**, and a yellow dot that sweeps along the display. If it is
mirrored, rotated or scrambled, change `--start` (or see the symptom table in
the build notes).

Other sizes: `--width 32 --height 16` is two panels stacked on top of each
other (add `--rotate-odd-panels` if the lower one is upside down).

### Brightness, gamma, current

* `--brightness` (0 to 1, default 0.5) is perceptual brightness. It is applied
  before gamma, so 0.5 uses far less than half the current.
* `--gamma 2.2` is applied to the data sent to WLED, so dim colours look right.
  If everything looks too dark, try `--gamma 1.0`.
* Keep WLED's maximum-current limit set (about 6000 mA for both panels), and
  keep the fuses in the supply wiring. Software limits do not replace the fuses.

## Controlling it

From the web page (works on a phone if you start with `--host 0.0.0.0`; there is
no password, so only do that on a network you trust), or with the JSON API:

```bash
curl -X POST localhost:8080/api/set -H 'Content-Type: application/json' -d '{"effect":"snow"}'
curl -X POST localhost:8080/api/set -H 'Content-Type: application/json' -d '{"power":false}'
curl -X POST localhost:8080/api/set -H 'Content-Type: application/json' -d '{"text":"Happy Christmas Adam"}'
curl localhost:8080/api/state
```

Keys: `effect`, `auto` (true = playlist), `brightness` (0 to 1), `power`, `text`.
Several can be sent together. This makes it easy to drive from cron, Home
Assistant (a `rest_command`) or a script, e.g. on at dusk and off at bedtime.

When you switch off, black frames are sent and the program also tells WLED
`{"on": false}`; switching on sends `{"on": true}`. Use `--no-wled-control` to
stop it calling WLED's JSON API.

## Effects

| name | what it does |
|---|---|
| `tree` | pixel Christmas trees (a row of four on 64x8) with twinkling baubles, pulsing stars and falling snow |
| `sleigh` | Santa's sleigh and two reindeer (red nose included) fly across a starry sky, leaving glitter behind |
| `santa` | Santa waves and "says" HO HO HO, typed out letter by letter |
| `elves` | five elves in green, red and blue march along and hop to the beat |
| `snowmen` | three snowmen with red, green and blue scarves take turns to wave |
| `presents` | wrapped presents in all shapes and colours slide along and hop in a wave, glinting as they go |
| `flakes` | big, glinting snowflakes in three sizes drift down (the large ones fall fastest) |
| `snowballs` | two snowmen lob snowballs at each other; some hit (with a splat), some miss |
| `rink` | a penguin belly-slides one way while a skater glides the other, leaving trails on the ice |
| `greetings` | Merry Christmas in 15 languages, one after another (edit the `GREETINGS` list in `effects.py`) |
| `pudding` | three Christmas puddings with holly, set alight: blue brandy flames whoosh up, flicker with golden tips and slowly die down |
| `chimney` | Santa's legs kick out of a chimney, puffing soot, while he calls "HELP!", "OH NO!" and "STUCK!" |
| `stophere` | a flashing "SANTA, STOP HERE!" sign. The sleigh zooms straight past it, then reverses back with its reversing light blinking, overshoots, lobs a present out and floors it. IT WORKS! |
| `chase` | Santa runs after Rudolph shouting COME BACK!, then Rudolph chases him back the other way, nose flashing red and blue like a police siren. HO HO NO! |
| `baubles` | big baubles in every colour (plain, striped and spotted) bob and sway on a green fir background, glinting |
| `snow` | snowfall over a dark blue sky |
| `text` | scrolling message in red, green, gold and white (`--text "..."`) |
| `twinkle` | random fairy-light sparkles |
| `candy` | a row of striped candy canes (red and white, every third peppermint green) hopping in a wave, glinting and now and then twirling round |
| `eyes` | a pair of big googly eyes, like the LED eyes on the back of a lorry, one per panel: they glance about, blink, wink, roll, go cross-eyed, get sleepy, cross or startled, and follow a snowflake as it drifts down between them |
| `meter` | a naughty-or-nice meter across both panels, red NAUGHTY at one end and green NICE at the other. It scans whoever walks past, the needle jitters and swings while it decides, creeps towards NICE, wobbles, then lands: NICE! with sparkles, NAUGHTY! with a lump of coal, or now and then SYSTEM ERROR: TOO NAUGHTY |
| `countdown` | "N SLEEPS TO CHRISTMAS", worked out from today's date |
| `rainbow` | colour test |
| `test` | orientation test pattern |

The default playlist cycles through all of these except `rainbow` and `test`, with a cross-fade. Pass
`--effect NAME` to lock to one.

## Drawing your own pictures (sprites)

Pictures are drawn as text in `ledmatrix/sprites.py`: one string per row, a
letter per colour and a full stop for "see-through". Santa, the sleigh, the
reindeer, the elves, the snowmen, the snowflakes, the presents, the penguin, the skater, the running Santa, the chimney, the baubles, the pudding and the candy canes are all made this way, so changing them is just editing
the letters. For example, a little gift box:

```python
GIFT = Sprite([
    "..RR.RR..",
    "...RRR...",
    "YYYYRYYYY",
    "YYYYRYYYY",
    "RRRRRRRRR",
    "YYYYRYYYY",
])
```

The colour letters are in the `COLOURS` table at the top of that file (`R` red,
`G` green, `Y` gold, `W` white, `S` skin, `N` brown, `U` blue and so on) and
you can add your own. Draw it on a frame inside an effect with
`GIFT.blit(frame, x, y)`; it is clipped at the edges, so it can slide on and
off. `sprite.flipped()` mirrors it, and `elf(colour)` shows how to give one
picture a different colour per copy.

On a taller display (16 rows or more) the scenes scale the pictures up
automatically.

## Adding your own effect

Add a class to `ledmatrix/effects.py`:

```python
class Pulse(Effect):
    name = "pulse"
    label = "Pulse"

    def render(self, t, dt):
        f = self.blank()                      # (height, width, 3) floats, 0..1
        f[:, :] = RED * (0.5 + 0.5 * np.sin(t * 2))
        return f
```

then add it to the `EFFECTS` list at the bottom. It appears in the web page
straight away. To put it in the playlist, add `("pulse", 10)` to
`DEFAULT_PLAYLIST` in `ledmatrix/show.py`.

## Start at boot on the Pi

See `ledmatrix.service` for a systemd unit. It already has the flags used on this build; change the WLED address and paths to suit.

## Notes and limits

* Wi-Fi UDP at 30 fps is fine for 512 pixels. An occasional dropped packet is
  hardly visible. The pixels themselves take about 15 ms to clock out, so about
  60 fps is the hardware limit.
* WLED returns to its own effect a couple of seconds after frames stop, so if
  you stop this program the matrix goes back to whatever WLED was set to.
* Only capitals, digits and basic punctuation are in the scrolling-text font.
  Lowercase is shown as capitals and other characters as `?`.
* Built and run on the hardware in `docs/`: the orientation test and the
  `--physical --start br` settings are confirmed on it. The packet format, frame
  rate and controls are also covered by the tests, which use a fake WLED
  listener. Some of the newer scenes have only been checked in the simulator.

## Licence

MIT, see [LICENSE](LICENSE). Reuse it, change it, build your own. If you wire up
mains-powered parts or a power supply, check your work carefully and keep the fuses in.
