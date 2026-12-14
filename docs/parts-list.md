# Parts list

Everything that went into the build. Item numbers are the AliExpress / eBay
listing IDs. Listings change or disappear, so check the details before you buy
the same thing.

## Electronics

| Qty | Part | Source | Listing | Notes |
|---|---|---|---|---|
| 2 | Xnbada flexible WS2812B LED matrix panel, 8 x 32 (256 LEDs each) | AliExpress | item 1005007218748810 | 5 V. Each panel is 32 cm wide and about 8 cm tall (10 mm pixel pitch), so two side by side make a 64 x 8 display of 512 LEDs. The panels are chained data-out to data-in. |
| 1 | GLEDOPTO ESP32 WLED controller, mic + UART version | AliExpress | item 1005009233978202 | Takes 5 to 24 V in, push-in terminals (no screwdriver needed), runs WLED. The LED data output used here is **GPIO16** (the G / D / V terminals). GPIO2 is a second output and is left unused. |
| 1 | 5 V 10 A plug-in power supply, UK plug | eBay | item 377624684810 | Listing says it is certified; check the markings on the unit itself. The DC lead is cut off and wired into the connectors below. |
| 1 | **Phase 2:** LED switching power supply A-300AB-5, 5 V 60 A 300 W (for the 4-panel version) | eBay UK | item 366752602901 | Listed as new (other), from a private seller, no returns. The unit's label gives the input as 200 to 240 V AC at 3.8 A (no voltage switch) and the output as 5 V 60 A. The listing does not state the terminal count, so check the markings on the unit. Mains wiring and an earthed case are needed; see build-notes.md. |

## Power distribution

| Qty | Part | Source | Listing | Notes |
|---|---|---|---|---|
| 2 | WAGO 221-415 five-way lever connector | eBay | item 297164030346 | One block for +5 V, one for 0 V (there is no earth, only + and -). Check the listing for the pack size you are buying. |
| 3+ | Inline fuse holders | eBay | item 820334146562 | One in the + feed of each panel, one for the controller. |
| 1 set | Glass fuses, 19 mm set | eBay | item 144666519141 | Ordered 2 A, 3 A and 5 A, 10 of each. In use: **5 A** for each panel, **2 A** for the controller. Check the listing for the fuse size to be sure it matches the holders. |
| - | 16 to 18 AWG stranded wire, red and black | any | - | For the power runs. Ferrules or tinning the ends helps in the push-in terminals and lever connectors. |

## Mounting

| Qty | Part | Source | Notes |
|---|---|---|---|
| 1 | Back board | Offcut | A piece of laminate floor plank, 20 cm x 140 cm, cut to about 70 x 13 cm and painted matte black. Slots are cut in it so the wires on the back of the panels pass through. |
| - | Diffuser | Your choice | Frosted perspex or tracing paper in front of the LEDs. An optional egg-crate grid (card or foam board, 10 to 15 mm deep) between the panel and the diffuser keeps each pixel crisp. |
| - | Frame sides | Offcut | Strips of the same laminate, about 3.5 cm wide, stood on edge around the board. |
| - | Double-sided tape / hot glue | any | Holds the panels down and gives the wires strain relief. |

## Computer

Anything on the same network that can run Python 3 with numpy: a Raspberry Pi,
a spare Linux box, or a VM. It sends frames over Wi-Fi to the controller, so
there is no USB link to the display.

## Tools used

Multimeter (to check the polarity and voltage of the cut-off power supply
before connecting anything), soldering iron (tinning wire ends), wire
strippers, drill and jigsaw for the laminate.
