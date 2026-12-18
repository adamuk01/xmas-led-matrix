# Build notes

How the hardware goes together, what to set in WLED, and what went wrong on
the way. See [parts-list.md](parts-list.md) for what to buy.

```
 Raspberry Pi / PC                  Wi-Fi (UDP, DDP)              ESP32 controller
 python -m ledmatrix  ------------------------------------>  running WLED
                                                                    | GPIO16 (data)
 5 V 10 A supply --+-- fuse 5 A --> panel 1 (middle pads)           v
                   +-- fuse 5 A --> panel 2 (middle pads)      panel 1  DIN -> DOUT
                   +-- fuse 2 A --> controller                         |
                                                                       v
                                                                 panel 2  DIN -> DOUT (unused)
```

## Power

* **Supply:** a 5 V 10 A plug-in adapter with the lead cut off. Before wiring it
  up, measure the output with a multimeter and confirm the voltage and which
  wire is + and which is -. Never connect + to -.
* **Distribution:** two WAGO 221-415 blocks, one for +5 V and one for 0 V. The
  supply feeds each block, and each panel and the controller take their power
  from them. There is no earth in a 5 V system, only + and -.
* **Fuses:** a 5 A fuse in the + feed to each panel and a 2 A fuse to the
  controller. The thin tracks on the flexible panels are the weak point, so the
  fuses are there to protect them.
* **Current limit:** in WLED, set the maximum current to about **6000 mA** for
  both panels together. Software limits do not replace the fuses.
* **Power injection:** each panel has its own power feed, soldered at the middle
  of the panel, instead of passing power through the data connectors. This
  keeps the brightness even along the whole display.

## The panels' connections

Each 8 x 32 panel has three sets of solder pads on the back, about 12 cm apart:

| Position | Pads | Fitted |
|---|---|---|
| One end | 5V, GND, DOUT | a short lead with a plug |
| Middle | 5V, GND | bare red and black wires, for power |
| Other end | 5V, GND, DIN | a short lead with a plug |

![The back of one panel](images/panel-back.jpg)

The wire colours looked like red = 5 V, **white = GND** and green = data. Do not
assume white is power: go by the labels printed next to the pads, and check with
a multimeter.

### Wiring map

![Wiring: one supply, two panels and the controller](images/wiring-2-panels.png)

| From | To |
|---|---|
| Controller GPIO16 terminals (G, D) | panel 1 DIN lead: GND to G, DIN to D. Leave the red 5 V wire out of the V terminal and insulate its end |
| Panel 1 DOUT plug | panel 2 DIN plug |
| Panel 2 DOUT plug | not used (tape it up) |
| Each panel's middle bare red / black pair | the +5 V block (through its own 5 A fuse) and the 0 V block |
| Controller power terminals | the +5 V block (2 A fuse) and the 0 V block |

The controller's two LED outputs are GPIO16 (the G / D / V terminals) and GPIO2.
Only GPIO16 is used, and both panels chain on that single data line.

The controller's V terminal just passes through the controller's own 5 V input,
so it is not a power source for the panels. Data leads carry only GND and data;
the panels get their power from the blocks. Keeping the red wire disconnected
also matters if you later add a second supply, because joining the + sides of
two supplies is harmful.

## Phase 2: four panels on one 5 V 60 A supply (64 x 16)

The build above is phase 1: two panels, one 5 V 10 A supply. Phase 2 stacks two
more panels under the first two to make a 64 x 16 display of 1024 LEDs. This
layout is built and working: the command is below. (The 4-panel, one-supply wiring
shown here is as built; the rows' orientation had to be found with the test pattern.)

![Wiring: one 5 V 60 A supply, four panels and the controller](images/wiring-4-panels.png)

* **Supply:** a 5 V 60 A 300 W unit (A-300AB-5 type) with three V+ and three COM
  terminals. They are one rail joined inside the unit, so they are not separate
  outputs, but spreading the wiring across them keeps each terminal and wire
  lightly loaded. Pair 1 feeds the controller (2 A fuse). Pairs 2 and 3 each feed
  a pair of WAGO blocks (+5 V and 0 V) that power two panels, each through its
  own 5 A fuse. Use each V+ with its matching COM.
* **Data:** GPIO16 drives panel 1, which chains to panel 2. GPIO2 drives panel 3,
  which chains to panel 4. Each output carries 512 LEDs, which gives about twice
  the frame rate of one 1024-LED chain (a single chain is limited to about 30 fps
  by the WS2812B timing). Set up both outputs in WLED, 512 LEDs each.
* **Run it with:** the command that works on the built version (top row fed from the
  left, bottom row from the right, GPIO2 and GPIO16 swapped so the first output
  feeds the top row):
  `python -m ledmatrix --wled 192.168.1.157 --width 64 --height 16 --panel-height 8 --physical --start bl,br --brightness 0.4`.
  Find your own with `--effect test` (see the orientation section). `--start` takes
  one corner per panel row, top to bottom. If the first output feeds the **bottom**
  row, add `--bottom-first`; if a lower row is mounted upside-down, add
  `--rotate-odd-panels`. Scenes scale by height / 8, so sprites may need redrawing
  for 16 rows.
* **Current:** set WLED's maximum current to about **12000 mA** for four panels.
  WLED's default of 850 mA is far too low for 1024 LEDs: it dims the output so
  much that streamed (DDP) frames look completely blank while WLED itself still
  shows a little light.
    The supply could deliver far more, but the thin tracks on the panels cannot.
  Keep the 5 A fuses.
* **Before connecting panels:** wire the mains side properly (earth to the case
  earth screw, a 5 A fuse in the plug, since the supply is rated 3.8 A input and a 3 A fuse is too small, mains terminals covered), then
  switch on with nothing connected and adjust the trimmer until the output
  reads 5.0 to 5.1 V.
* **One supply:** with a single supply the ground is shared anyway, but keep the
  red wire of each data lead disconnected, because the controller's V terminal is
  only a thin pass-through.

## Mounting

This is how it was laid out. Adjust it to what you actually build.

* The back board is a laminate offcut, about 70 x 13 cm, painted matte black.
  Trim off the tongue and groove edges and peel any foam backing off first.
* Cut a slot about 15 x 35 mm at each of the three pad clusters, so the wires
  go through to the back and the panels lie flat. Work out where each panel
  sits first. The clusters are symmetrical along the panel, at roughly 4, 16 and
  28 cm from the ends, and about 2 cm in from the long edge.
* Put hot glue over each solder joint and let the wires loop with a little
  slack on the back, so a tug cannot lift a pad.
* Fix the controller, WAGO blocks and fuses to the back. The back faces the
  wall, so leave a few centimetres of clearance with a spacer frame or a French
  cleat.
* Test everything with the panels loose before you stick them down.
* Mount both panels the same way up and butt them together tightly. Any gap
  breaks the pixel spacing across the join.
* In front: a diffuser (frosted perspex or tracing paper), with an optional
  egg-crate grid between it and the LEDs for sharper pixels.

## WLED setup

1. First boot: the controller makes a Wi-Fi network called **WLED-AP**
   (password `wled1234`, address 4.3.2.1). Join it, enter your home Wi-Fi
   details and it reconnects. It only works on 2.4 GHz.
2. **Config > LED Preferences:** data pin GPIO **16**, **512** LEDs, a maximum
   current of about 6000 mA, and the right colour order.
3. **Config > 2D Configuration:** leave it as a **1D strip** when using
   `--physical` (below). If you would rather set the matrix up in WLED and
   run the program without `--physical`, use one 64 x 8 matrix with the first
   LED at the bottom-right, vertical, serpentine. Do not combine both
   methods, because the mapping would be applied twice.
4. **Config > Sync Interfaces:** receiving UDP realtime is on by default, and
   DDP needs nothing more.

## Running it

The command that works on this build:

```bash
python -m ledmatrix --wled 192.168.1.102 --physical --start br --brightness 0.4
```

Use your own controller's address in place of 192.168.1.102. The `--physical`
flag makes the program do the wiring translation itself, so WLED can stay a
plain 1D strip. `--start br` says that LED 0 is at the bottom-right corner of
the display as you look at it, with the columns zig-zagging upwards first.

## Finding the right orientation

Test each panel on its own first, with the length set to 256. This tells you
which panel or connection is at fault if something is wrong. Then chain them
and run the test pattern at low brightness:

```bash
python -m ledmatrix --wled 192.168.1.102 --physical --start br --effect test --brightness 0.2
```

You should see red at top left, green at top right, blue at bottom left, white
at bottom right, and a yellow pixel sweeping along the display.

| What you see | Cause and fix |
|---|---|
| The four corner pixels all land on the bottom row, and the scanner runs up and down the columns | WLED is treating the 512 LEDs as an unmapped strip. Add `--physical`, or set up the 2D matrix in WLED, but not both. |
| Everything is mirrored or upside down | Change `--start` (`tl`, `tr`, `bl`, `br`) to the corner where LED 0 is. |
| Only the second panel is wrong | Try `--rotate-odd-panels`, or check which end of each panel has the DIN lead. |
| Colours are wrong (red shows as green, say) | Change the colour order in WLED's LED preferences. |
| Part of a panel is dark | A solder joint or pad is bad. Everything after the break goes dark or flickers. |

To find out how the LEDs are ordered, with no mapping in the way, set WLED to a
1D strip and use a single-LED segment. Set it to 0 to 1, then 7 to 8, 8 to 9 and
256 to 257, and note where each one lights.

## Safety

* Check the supply's voltage and polarity before connecting anything.
* Keep the fuses in. Use the current limit in WLED as well.
* This is for indoor use. Do not run it unattended at full brightness at first:
  turn the brightness up in steps and feel the panels and wiring for warmth.
