import datetime
import http.client
import json
import socket
import struct
import unittest

import numpy as np

from ledmatrix.control import Controller
from ledmatrix.effects import EFFECTS, _phase, countdown_text
from ledmatrix.font import _CHARS, _DATA, render_text
from ledmatrix.layout import Layout
from ledmatrix.outputs import DDPOutput
from ledmatrix import effects
from ledmatrix.effects import NEW_YEAR_GREETINGS, NEW_YEAR_GREETINGS_TALL
from ledmatrix.show import NEW_YEAR_PLAYLIST, Show, theme_for
from ledmatrix.effects import GREETINGS
from ledmatrix.font import _CHARS
from ledmatrix.sprites import (
    CANE_HEIGHT, CANE_WIDTH, CHIMNEY, COLOURS, FLAKES, PENGUIN_SLIDE, PRESENT_SHAPES, REINDEER, REINDEER_NOSE, SANTA, SANTA_LEGS, SANTA_RUN, Sprite, bauble,
    candy_cane,
    skater, snowman,
)
from ledmatrix.sim import FrameHub, SimServer


class FontTests(unittest.TestCase):
    def test_table_complete(self):
        self.assertEqual(len(_CHARS), len(_DATA))
        self.assertEqual(len(_CHARS), 59)

    def test_letter_I_shape(self):
        bm, owner = render_text("I")
        self.assertEqual(bm.shape, (7, 6))  # 5 columns + 1 spacing
        self.assertTrue(bm[:, 2].all())  # the stem is a full column
        self.assertFalse(bm[:, 5].any())  # spacing column is blank
        self.assertTrue(bm[0, 1] and bm[0, 3] and bm[6, 1] and bm[6, 3])  # serifs

    def test_scale_and_fallback(self):
        bm, owner = render_text("a~", scale=2)
        self.assertEqual(bm.shape, (14, 24))
        self.assertEqual(len(owner), 24)
        q, _ = render_text("?", scale=2)
        self.assertTrue(np.array_equal(bm[:, 12:], np.repeat(np.repeat(render_text("?")[0], 2, 0), 2, 1)))
        self.assertEqual(q.shape, (14, 12))


class LayoutTests(unittest.TestCase):
    def test_maps_are_permutations(self):
        for kw in (
            {},
            {"wiring": "rows"},
            {"start": "br", "rotate_odd_panels": True},
            {"wiring": "rows", "serpentine": False},
            {"start": "tr", "wiring": "columns", "rotate_odd_panels": True},
        ):
            m = Layout(**kw).physical_index_map()
            self.assertEqual(sorted(m.ravel().tolist()), list(range(512)), kw)

    def test_default_wiring(self):
        m = Layout().physical_index_map()
        self.assertEqual(m[0, 0], 0)
        self.assertEqual(m[7, 0], 7)  # first column runs down
        self.assertEqual(m[7, 1], 8)  # second column starts at the bottom...
        self.assertEqual(m[0, 1], 15)  # ...and runs up
        self.assertEqual(m[0, 31], 255)  # column 31 ends at the top...
        self.assertEqual(m[0, 32], 256)  # ...and the zig-zag carries on into panel 2
        self.assertEqual(m[7, 32], 263)

    def test_stacked_wiring(self):
        m = Layout(width=32, height=16).physical_index_map()
        self.assertEqual(sorted(m.ravel().tolist()), list(range(512)))
        self.assertEqual(m[8, 0], 256)  # second panel continues the chain below

    def test_bottom_first(self):
        lay = Layout(width=64, height=16, start="bl", bottom_first=True)
        m = lay.physical_index_map()
        self.assertEqual(sorted(m.ravel().tolist()), list(range(1024)))
        self.assertEqual(m[15, 0], 0)  # first LED: bottom-left of the bottom row
        self.assertEqual(m[8, 0], 7)  # first column runs up that row
        self.assertEqual(m[7, 0], 512)  # the second output starts the top row
        top = Layout(width=64, height=16, start="bl").physical_index_map()
        self.assertEqual(top[7, 0], 0)  # default order is unchanged: first output = top row

    def test_per_row_start(self):
        m = Layout(width=64, height=16, start="br,bl").physical_index_map()
        self.assertEqual(sorted(m.ravel().tolist()), list(range(1024)))
        same = Layout(width=64, height=16, start="br").physical_index_map()
        self.assertTrue((m[:8] == same[:8]).all())  # top row is plain br
        self.assertEqual(m[15, 0], 512)  # bottom row: LED 0 of its chain at the bottom-left
        with self.assertRaises(ValueError):
            Layout(width=64, height=16, start="br,bl,tl")

    def test_validation(self):
        with self.assertRaises(ValueError):
            Layout(height=15)
        with self.assertRaises(ValueError):
            Layout(wiring="diagonal")


class ShowTests(unittest.TestCase):
    def test_every_effect_renders_in_range(self):
        for cls in EFFECTS:
            e = cls(64, 8, rng=np.random.default_rng(3))
            t = 0.0
            for _ in range(200):
                f = e.render(t, 1 / 30)
                t += 1 / 30
                self.assertEqual(f.shape, (8, 64, 3), cls.name)
                self.assertEqual(f.dtype, np.float32, cls.name)
                self.assertGreaterEqual(float(f.min()), 0.0, cls.name)
                self.assertLessEqual(float(f.max()), 1.0 + 1e-6, cls.name)

    def test_test_pattern_corners(self):
        e = next(c for c in EFFECTS if c.name == "test")(64, 8)
        f = e.render(0.0, 0.0)
        self.assertGreater(f[0, 0, 0], 0.9)  # red top-left
        self.assertGreater(f[0, 63, 1], 0.85)  # green top-right
        self.assertGreater(f[7, 0, 2], 0.9)  # blue bottom-left

    def test_playlist_advances_and_fades(self):
        s = Show(64, 8, playlist=[("candy", 1), ("rainbow", 30)], seed=1)
        self.assertEqual(s.current, "candy")
        t = 0.0
        for _ in range(35):
            s.render(t, 1 / 30)
            t += 1 / 30
        self.assertEqual(s.current, "rainbow")
        self.assertIsNotNone(s._prev)  # still cross-fading
        for _ in range(40):
            s.render(t, 1 / 30)
            t += 1 / 30
        self.assertIsNone(s._prev)

    def test_select_stops_auto(self):
        s = Show(64, 8, seed=1)
        s.select("snow")
        self.assertFalse(s.auto)
        self.assertEqual(s.current, "snow")
        with self.assertRaises(KeyError):
            s.select("nope")

    def test_countdown_text(self):
        self.assertEqual(countdown_text(datetime.date(2026, 12, 25)), "MERRY CHRISTMAS")
        self.assertEqual(countdown_text(datetime.date(2026, 12, 24)), "1 SLEEP TO CHRISTMAS")
        self.assertEqual(countdown_text(datetime.date(2026, 11, 26)), "29 SLEEPS TO CHRISTMAS")
        self.assertEqual(countdown_text(datetime.date(2026, 12, 26)), "364 SLEEPS TO CHRISTMAS")


class SpriteTests(unittest.TestCase):
    def test_blit_and_clipping(self):
        sp = Sprite(["RR", "R."], {"R": (1.0, 0.0, 0.0)})
        f = np.zeros((4, 4, 3), np.float32)
        sp.blit(f, 1, 1)
        self.assertEqual(f[1, 1, 0], 1.0)
        self.assertEqual(f[1, 2, 0], 1.0)
        self.assertEqual(f[2, 1, 0], 1.0)
        self.assertEqual(f[2, 2, 0], 0.0)  # transparent pixel leaves the frame alone
        for x, y in ((-1, -1), (3, 3), (-5, 0), (0, 9), (4, 4)):  # partly or fully off-screen
            sp.blit(np.zeros((4, 4, 3), np.float32), x, y)
        g = np.zeros((4, 4, 3), np.float32)
        sp.blit(g, -1, 0)  # only the right-hand column of the sprite is visible
        self.assertEqual(g[0, 0, 0], 1.0)
        self.assertEqual(g[1, 0, 0], 0.0)

    def test_flip_scale_and_errors(self):
        sp = Sprite(["R.", ".."], {"R": (1.0, 0.0, 0.0)})
        self.assertTrue(sp.flipped().mask[0, 1])
        f = np.zeros((4, 4, 3), np.float32)
        sp.blit(f, 0, 0, scale=2)
        self.assertEqual(int((f[:, :, 0] > 0).sum()), 4)  # one pixel became a 2x2 block
        with self.assertRaises(ValueError):
            Sprite(["!"])

    def test_art_is_consistent(self):
        for frame in SANTA:
            self.assertEqual((frame.height, frame.width), (8, 7))
        self.assertIn("C", COLOURS)


class SceneTests(unittest.TestCase):
    def effect(self, name, w=64, h=8):
        cls = next(c for c in EFFECTS if c.name == name)
        return cls(w, h, rng=np.random.default_rng(2))

    def test_every_effect_other_sizes(self):
        for w, h in ((32, 16), (16, 8), (96, 8)):
            for cls in EFFECTS:
                e = cls(w, h, rng=np.random.default_rng(1))
                t = 0.0
                for _ in range(120):
                    f = e.render(t, 1 / 30)
                    t += 1 / 30
                    self.assertEqual(f.shape, (h, w, 3), (cls.name, w, h))
                    self.assertGreaterEqual(float(f.min()), 0.0, (cls.name, w, h))
                    self.assertLessEqual(float(f.max()), 1.0 + 1e-6, (cls.name, w, h))

    def test_sleigh_moves_right(self):
        e = self.effect("sleigh")
        body = np.array(COLOURS["D"], np.float32)

        def mean_x_at(seconds):
            e.reset()
            frame = None
            for _ in range(int(seconds * 30)):
                frame = e.render(0.0, 1 / 30)
            hit = np.isclose(frame, body, atol=0.01).all(axis=2)
            self.assertTrue(hit.any(), "sleigh body should be on screen")
            return np.nonzero(hit)[1].mean()

        self.assertLess(mean_x_at(2.0), mean_x_at(3.0))

    def test_santa_phrase_fits_width(self):
        self.assertEqual(self.effect("santa", 64, 8).phrase, "HO HO HO")
        self.assertEqual(self.effect("santa", 32, 8).phrase, "HO")
        self.assertIsNone(self.effect("santa", 12, 8).phrase)

    def test_santa_types_out_text(self):
        e = self.effect("santa")
        first = e.render(0.0, 0.0)
        for _ in range(60):
            last = e.render(0.0, 1 / 30)  # about 2 s: several letters shown
        self.assertGreater(int((last[:, 20:] > 0.5).any(axis=2).sum()), int((first[:, 20:] > 0.5).any(axis=2).sum()))

    def test_new_sprites_are_rectangular(self):
        for name, rows in PRESENT_SHAPES.items():
            self.assertEqual(len({len(r) for r in rows}), 1, name)
        for frame in snowman((1.0, 0.0, 0.0)):
            self.assertEqual((frame.height, frame.width), (8, 9))
        self.assertEqual([len(f) for f in FLAKES], [2, 2, 1])
        self.assertEqual([f[0].height for f in FLAKES], [7, 5, 3])

    def test_snowmen_take_turns(self):
        e = self.effect("snowmen")
        self.assertEqual(e.n, 3)
        scarves = {tuple(m[0].rgb[4, 3]) for m in e.men}  # the scarf pixel of each snowman
        self.assertEqual(len(scarves), 3)
        e.render(0.0, 0.0)
        a = e.render(0.0, 0.3)   # snowman 0 waving (odd or even beat)
        b = e.render(0.0, 0.2)
        self.assertFalse(np.array_equal(a, b), "the active snowman should wave")

    def test_presents_wrap_off_screen(self):
        for w, h in ((64, 8), (32, 16), (16, 8)):
            e = SceneTests.effect(self, "presents", w, h)
            self.assertGreaterEqual(e.length - e.maxw, e.w, (w, h))
        e = self.effect("presents")
        first, later = e.render(0.0, 0.0), None
        for _ in range(90):
            later = e.render(0.0, 1 / 30)
        self.assertFalse(np.array_equal(first, later))
        self.assertGreater(float(later.sum()), 10.0)

    def test_flakes_stay_in_play(self):
        e = self.effect("flakes")
        for _ in range(600):
            e.render(0.0, 1 / 30)
        for kind, x, y, vy, *_ in e.flakes:
            self.assertGreater(y, -e.sizes[kind] - 1)
            self.assertLess(y, e.h)
        self.assertEqual(sorted({f[0] for f in e.flakes}), [0, 1, 2])

    def test_rink_sprites(self):
        self.assertEqual((PENGUIN_SLIDE.height, PENGUIN_SLIDE.width), (4, 8))
        for fr in skater((0.0, 0.0, 1.0)):
            self.assertEqual((fr.height, fr.width), (7, 5))

    def test_greetings_font_and_no_dead_air(self):
        for phrase in GREETINGS:
            self.assertTrue(set(phrase) <= set(_CHARS), phrase)  # no '?' fallbacks
        e = self.effect("greetings")
        seen = set()
        for i in range(30 * 40):  # 40 seconds
            f = e.render(0.0, 1 / 30)
            if i > 30:
                self.assertTrue(bool((f.max(axis=2) > 0.6).any()), f"blank frame at {i}")
            seen.add(e.next)
        self.assertGreater(len(seen), 5)  # it moves on through the languages

    def test_greetings_wraps_the_whole_list(self):
        e = self.effect("greetings")
        for _ in range(30 * 400):
            e.render(0.0, 1 / 30)
        self.assertLess(e.next, len(GREETINGS))

    def test_snowball_fight_takes_turns_and_hits(self):
        e = self.effect("snowballs")
        turns, phases, hits, misses = set(), set(), 0, 0
        for _ in range(30 * 90):
            f = e.render(0.0, 1 / 30)
            self.assertEqual(f.shape, (8, 64, 3))
            self.assertTrue(0.0 <= float(f.min()) and float(f.max()) <= 1.0 + 1e-6)
            turns.add(e.turn)
            phases.add(e.phase)
            if e.phase == "fly" and e.ptime < 1 / 30:
                hits += e.ball["hit"]
                misses += not e.ball["hit"]
        self.assertEqual(turns, {0, 1})
        self.assertEqual(phases, {"wind", "fly", "after"})
        self.assertGreater(hits, 0)
        self.assertGreater(misses, 0)

    def test_snowball_arc_stays_on_the_display(self):
        e = self.effect("snowballs")
        for _ in range(30 * 60):
            e.render(0.0, 1 / 30)
            if e.phase == "fly":
                for u in (0.0, 0.25, 0.5, 0.75, 1.0):
                    _, y = e._pos(u)
                    self.assertGreaterEqual(y, -0.01)
                    self.assertLessEqual(y, e.h)

    def test_rink_has_ice_and_moving_actors(self):
        e = self.effect("rink")
        a = e.render(0.0, 1 / 30)
        self.assertGreater(float(a[-1].sum()), 5.0)  # the ice row is lit
        for _ in range(60):
            b = e.render(0.0, 1 / 30)
        self.assertFalse(np.array_equal(a[:-1], b[:-1]))

    def test_chimney_sprites_fit_the_display(self):
        self.assertEqual(CHIMNEY.width, 8)
        for legs in SANTA_LEGS:
            self.assertEqual(legs.width, 8)
        # legs + chimney + one row of roof fill an 8-row display exactly
        self.assertEqual(SANTA_LEGS[0].height + CHIMNEY.height + 1, 8)

    def test_pudding_flames_are_blue_and_flare(self):
        e = self.effect("pudding")
        self.assertEqual(e.n, 3)
        blues = []
        for _ in range(int(30 * e.CYCLE)):
            f = e.render(0.0, 1 / 30)
            top = f[: e.y0 + e.k]  # above and around the top of the puddings
            blues.append(float(top[:, :, 2].mean() - top[:, :, 0].mean()))
        self.assertGreater(float(np.mean(blues)), 0.0)  # brandy burns blue, not red
        blaze = [e._blaze(0)]
        for _ in range(int(30 * e.CYCLE)):
            e.clock += 1 / 30
            blaze.append(e._blaze(0))
        self.assertGreater(max(blaze), 1.2)  # the whoosh when it's lit
        self.assertLess(min(blaze), 0.6)  # and it dies down before the next lighting
        self.assertTrue(bool((f[-1].max(axis=1) > 0.2).any()))  # plates on the bottom row

    def test_eyes_look_around_and_blink(self):
        e = self.effect("eyes")
        self.assertEqual(len(e.cxs), 2)  # one eye per panel
        self.assertLess(e.cxs[0], 32)
        self.assertGreater(e.cxs[1], 32)
        lit, gazes = [], set()
        for _ in range(30 * 30):
            f = e.render(0.0, 1 / 30)
            lit.append(int((f.max(axis=2) > 0.3).sum()))
            gazes.add(round(e.state[0]["gx"], 1))
        self.assertGreater(max(lit), 150)  # two big open eyes
        self.assertLess(min(lit), max(lit) / 2)  # and they blink
        self.assertLess(min(gazes), -0.5)  # looking left
        self.assertGreater(max(gazes), 0.5)  # and right
        for name, _ in e.ROUTINES:  # every routine runs to the end
            e.reset()
            e.script = getattr(e, name)()
            for _ in range(30 * 8):
                e.render(0.0, 1 / 30)

    def test_candy_canes_are_striped_hooks(self):
        cane = candy_cane()
        self.assertEqual((cane.height, cane.width), (CANE_HEIGHT, CANE_WIDTH))
        reds = cane.mask & (cane.rgb[:, :, 1] < 0.5)
        whites = cane.mask & (cane.rgb[:, :, 1] > 0.5)
        self.assertGreater(int(reds.sum()), 5)
        self.assertGreater(int(whites.sum()), 5)
        self.assertTrue(cane.mask[1:3, -1].all())  # the hook curls down on the right
        self.assertFalse(cane.mask[3:, -1].any())
        e = self.effect("candy")
        self.assertGreaterEqual(e.n, 6)
        a = e.render(0.0, 1 / 30)
        for _ in range(20):
            b = e.render(0.0, 1 / 30)
        self.assertFalse(np.array_equal(a, b))  # they hop

    def test_chimney_kicks_puffs_and_speaks(self):
        e = self.effect("chimney")
        self.assertGreaterEqual(len(e.phrases), 4)
        first = e.render(0.0, 0.0)
        for _ in range(45):
            later = e.render(0.0, 1 / 30)
        self.assertFalse(np.array_equal(first, later))
        self.assertGreater(len(e.puffs), 0)
        # on a narrow display the speech simply has no room, but it must still run
        narrow = self.effect("chimney", 16, 8)
        for _ in range(60):
            narrow.render(0.0, 1 / 30)
        self.assertEqual(narrow.phrases, [])

    def test_baubles(self):
        e = self.effect("baubles")
        self.assertEqual(e.n, 7)
        cols = [tuple(np.round(sp.rgb[3, 0], 2)) for sp in e.sprites]
        self.assertTrue(all(a != b for a, b in zip(cols, cols[1:])), "neighbours differ in colour")
        first = e.render(0.0, 0.0)
        gap = first[:, 9]  # a column between the first two baubles: just background
        self.assertTrue(bool((gap[:, 1] > gap[:, 0]).all() and (gap[:, 1] > gap[:, 2]).all()))  # green
        glints = 0
        for _ in range(30 * 20):
            f = e.render(0.0, 1 / 30)
            self.assertTrue(0.0 <= float(f.min()) and float(f.max()) <= 1.0 + 1e-6)
            glints += sum(g > 0 for g in e.glint)
        self.assertGreater(glints, 0)
        self.assertFalse(np.array_equal(first, f))

    def test_bauble_sprites(self):
        for pattern in ("plain", "band", "dots"):
            sp = bauble((1.0, 0.0, 0.0), pattern)
            self.assertEqual((sp.height, sp.width), (7, 6))
        with self.assertRaises(ValueError):
            bauble((1.0, 0.0, 0.0), "stripes")

    def test_santas_legs_are_thick(self):
        for legs in SANTA_LEGS:
            for row in legs.mask[:3]:  # each leg is at least two pixels wide
                runs = np.diff(np.flatnonzero(np.diff(np.r_[0, row.astype(int), 0])))[::2]
                self.assertTrue((runs >= 2).all(), runs)

    def test_running_santa_sprites(self):
        for frame in SANTA_RUN:
            self.assertEqual((frame.height, frame.width), (8, 7))
        r, c = REINDEER_NOSE
        for deer in REINDEER:
            self.assertTrue(deer.mask[r, c])
            self.assertGreater(deer.rgb[r, c, 0], 0.9)  # the red nose

    def _santa_x(self, frame):
        hit = np.isclose(frame, np.array(COLOURS["S"], np.float32), atol=0.01).all(axis=2)
        return np.nonzero(hit)[1].mean() if hit.any() else None

    def test_chase_goes_there_and_back_with_a_siren(self):
        e = self.effect("chase")
        self.assertEqual(e.shout1[0], "COME BACK!")
        names = [n for n, _ in e.phases]
        xs = {"chase": [], "flee": []}
        blue_nose = False
        while e.clock < sum(d for _, d in e.phases) - 0.05:
            f = e.render(0.0, 1 / 30)
            name, local, _ = _phase(e.clock, e.phases)
            x = self._santa_x(f)
            if name in xs and x is not None:
                xs[name].append(x)
            if name == "flee":
                blue_nose |= bool(np.isclose(f, e.SIREN_BLUE, atol=0.01).all(axis=2).any())
        self.assertEqual(names, ["chase", "shout1", "flee", "shout2"])
        self.assertGreater(xs["chase"][-1], xs["chase"][0])  # left to right
        self.assertLess(xs["flee"][-1], xs["flee"][0])  # and back again
        self.assertTrue(blue_nose)

    def test_stop_here_reverses_and_delivers(self):
        e = self.effect("stophere")
        self.assertEqual(e.sign[0], "STOP HERE!")
        self.assertEqual(e.worked[0], "IT WORKS!")
        body = np.array(COLOURS["D"], np.float32)
        xs = []
        last = None
        while e.clock < sum(d for _, d in e.phases) - 0.05:
            f = e.render(0.0, 1 / 30)
            name, _, _ = _phase(e.clock, e.phases)
            hit = np.isclose(f, body, atol=0.01).all(axis=2)
            if name == "reverse" and hit.any():
                xs.append(np.nonzero(hit)[1].min())
            if name == "worked":
                last = f
        self.assertLess(xs[-1], xs[0])  # backing up to the left
        self.assertLessEqual(min(xs), xs[-1])  # overshoots, then settles
        box = last[-e.box.height * e.k :, e.box_x : e.box_x + e.box_w]
        self.assertGreater(float(box.max()), 0.5)  # the present is on the ground
        narrow = self.effect("stophere", 16, 8)
        for _ in range(int(30 * 16)):
            narrow.render(0.0, 1 / 30)

    def test_naughty_or_nice_meter_verdicts(self):
        from ledmatrix.effects import NaughtyNice
        seen = set()
        e = self.effect("meter")
        for _ in range(30):
            e._new_round()
            seen.add(e.outcome)
        self.assertEqual(seen, {"nice", "naughty", "error"})
        for outcome, lo, hi in (("nice", 0.8, 1.0), ("naughty", 0.0, 0.2), ("error", 0.0, 0.05)):
            e = NaughtyNice(64, 8, rng=np.random.default_rng(5), outcome=outcome)
            self.assertEqual([n for n, _ in e.phases], ["scan", "meter", outcome])
            last = None
            while e.round_clock < sum(d for _, d in e.phases) - 0.05:
                f = e.render(0.0, 1 / 30)
                name, local, _ = _phase(e.round_clock, e.phases)
                if name == "meter" and local > e.METER_T - 0.1:
                    self.assertTrue(lo <= e.v <= hi, (outcome, e.v))
                if name == outcome:
                    last = f
            self.assertGreater(float(last.max()), 0.5, outcome)
            if outcome == "naughty":  # the coal has landed on the floor
                self.assertEqual(int(round(e.coal_y)), 8 - e.coal.shape[0])
        self.assertEqual(e.ERROR_MSG, "SYSTEM ERROR: TOO NAUGHTY")
        narrow = NaughtyNice(16, 8, rng=np.random.default_rng(1), outcome="naughty")
        self.assertIsNone(narrow.labels)
        for _ in range(30 * 14):
            narrow.render(0.0, 1 / 30)

    def test_cracker_bangs_pops_and_changes_colour(self):
        for w, h in ((64, 8), (64, 16)):
            e = self.effect("cracker", w, h)
            dt = 1 / 30
            first = e.paper.copy()
            frames = [e.render(i * dt, dt) for i in range(int(e.cycle / dt))]
            tug = frames[int(e.TUG / dt) - 3]
            bang = frames[int(e.TUG / dt) + 1]
            self.assertGreater(bang.sum(), tug.sum() * 1.3)  # a flash
            self.assertEqual(len(e.items), 3)  # a hat and two presents
            hat = next(it for it in e.items if it[6])
            from ledmatrix.sprites import Art
            self.assertEqual(round(hat[2]), h - Art(hat[0], e.k).height)  # landed on the floor
            lo, hi = e._room()
            for sp, x, y, _, _, k, _ in e.items:
                self.assertGreaterEqual(x, lo)
                self.assertLessEqual(x + Art(sp, k).width, hi)
            colours = {tuple(first)}
            for _ in range(5):  # step into the middle of each following cycle
                e.render(0, dt)
                for _ in range(int(e.cycle / dt)):
                    e.render(0, dt)
                self.assertNotEqual(tuple(e.paper), tuple(first))  # never the same twice running
                self.assertGreater(np.abs(e.hat_colour - e.paper).sum(), 0.69)
                first = e.paper.copy()
                colours.add(tuple(first))
            self.assertGreaterEqual(len(colours), 3)

    def test_elves_wrap_off_screen(self):
        e = self.effect("elves")
        self.assertGreaterEqual(e.period, e.w + e.elf_w)
        self.assertEqual(len(e.elves), 5)


class ControllerTests(unittest.TestCase):
    def make(self):
        layout = Layout()
        return Controller(Show(64, 8, seed=1), layout, brightness=0.5)

    def test_apply_and_output(self):
        c = self.make()
        c.apply({"effect": "tree", "brightness": 0.25})
        self.assertEqual(c.show.current, "tree")
        self.assertFalse(c.show.auto)
        out = c.to_output(np.ones((8, 64, 3), np.float32))
        self.assertEqual(out.dtype, np.uint8)
        self.assertEqual(int(out[0, 0, 0]), 64)
        c.apply({"power": False})
        self.assertEqual(int(c.to_output(np.ones((8, 64, 3), np.float32)).max()), 0)

    def test_power_listener(self):
        c = self.make()
        seen = []
        c.add_power_listener(seen.append)
        c.apply({"power": False})
        c.apply({"power": False})
        c.apply({"power": True})
        self.assertEqual(seen, [False, True])

    def test_rejects_bad_input(self):
        c = self.make()
        for bad in (
            {"effect": "nope"},
            {"brightness": 2},
            {"brightness": True},
            {"power": "yes"},
            {"auto": 1},
            {"text": ""},
            {"text": "x" * 500},
            [],
        ):
            with self.assertRaises(ValueError, msg=str(bad)):
                c.apply(bad)
        self.assertEqual(c.brightness, 0.5)  # nothing half-applied

    def test_text(self):
        c = self.make()
        c.apply({"text": "Hello Adam"})
        self.assertEqual(c.show.current, "text")
        self.assertEqual(c.show.effects["text"].text, "Hello Adam")


class DDPTests(unittest.TestCase):
    def listen(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("127.0.0.1", 0))
        sock.settimeout(2)
        return sock, sock.getsockname()[1]

    def test_packets(self):
        rx, port = self.listen()
        out = DDPOutput("127.0.0.1", Layout(), gamma=1.0, port=port, json_control=False)
        frame = (np.arange(8 * 64 * 3) % 251).astype(np.uint8).reshape(8, 64, 3)
        out.send(frame)
        packets = [rx.recvfrom(2048)[0], rx.recvfrom(2048)[0]]
        hdr = [struct.unpack("!BBBBIH", p[:10]) for p in packets]
        self.assertEqual(hdr[0][0], 0x40)  # version 1, no push
        self.assertEqual(hdr[1][0], 0x41)  # version 1, push on the last packet
        self.assertEqual([h[4] for h in hdr], [0, 1440])  # byte offsets
        self.assertEqual([h[5] for h in hdr], [1440, 96])  # lengths
        self.assertEqual(hdr[0][1], hdr[1][1])  # same sequence number
        self.assertEqual(b"".join(p[10:] for p in packets), frame.tobytes())
        out.close()
        rx.close()

    def test_physical_order_and_gamma(self):
        rx, port = self.listen()
        layout = Layout()
        out = DDPOutput("127.0.0.1", layout, mode="physical", gamma=2.2, port=port, json_control=False)
        frame = np.zeros((8, 64, 3), np.uint8)
        frame[7, 1] = (255, 128, 0)  # panel 1, column 1, bottom -> LED number 8
        out.send(frame)
        data = b"".join(rx.recvfrom(2048)[0][10:] for _ in range(2))
        px = np.frombuffer(data, np.uint8).reshape(-1, 3)
        self.assertEqual(tuple(px[8]), (255, int(round(255 * (128 / 255) ** 2.2)), 0))
        self.assertEqual(int((px.sum(axis=1) > 0).sum()), 1)
        out.close()
        rx.close()

    def test_sequence_number_is_zero(self):
        # DDP sequence 0 means "not used", so WLED's out-of-sequence filter cannot drop frames
        rx, port = self.listen()
        out = DDPOutput("127.0.0.1", Layout(), port=port, json_control=False)
        for _ in range(5):
            out.send(np.zeros((8, 64, 3), np.uint8))
            self.assertEqual(rx.recvfrom(2048)[0][1], 0)
            self.assertEqual(rx.recvfrom(2048)[0][1], 0)
        out.close()
        rx.close()


class ServerTests(unittest.TestCase):
    def setUp(self):
        layout = Layout()
        self.ctrl = Controller(Show(64, 8, seed=1), layout)
        self.hub = FrameHub()
        self.server = SimServer(self.ctrl, self.hub, host="127.0.0.1", port=0)
        self.server.start()
        self.port = self.server.port

    def tearDown(self):
        self.server.stop()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request(method, path, body=body, headers=headers or {})
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, data

    def test_page_and_state(self):
        status, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"<canvas", body)
        status, body = self.request("GET", "/api/state")
        state = json.loads(body)
        self.assertEqual((state["width"], state["height"]), (64, 8))
        self.assertIn("tree", [e["name"] for e in state["effects"]])

    def test_set_effect_and_errors(self):
        js = {"Content-Type": "application/json"}
        status, body = self.request("POST", "/api/set", json.dumps({"effect": "snow", "brightness": 0.3}), js)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["current"], "snow")
        self.assertEqual(self.ctrl.brightness, 0.3)
        status, _ = self.request("POST", "/api/set", json.dumps({"effect": "x"}), js)
        self.assertEqual(status, 400)
        status, _ = self.request("POST", "/api/set", "not json", js)
        self.assertEqual(status, 400)
        status, _ = self.request("POST", "/api/set", json.dumps({"power": False}), {"Content-Type": "text/plain"})
        self.assertEqual(status, 415)
        self.assertTrue(self.ctrl.power)
        status, _ = self.request("GET", "/nope")
        self.assertEqual(status, 404)

    def test_stream_delivers_frame(self):
        self.hub.publish(np.full((8, 64, 3), 7, np.uint8))
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", "/stream")
        resp = conn.getresponse()
        self.assertEqual(resp.status, 200)
        self.assertEqual(resp.getheader("Content-Type"), "text/event-stream")
        line = resp.fp.readline()
        self.assertTrue(line.startswith(b"data: "))
        import base64

        raw = base64.b64decode(line[6:].strip())
        self.assertEqual(raw, bytes([7]) * (8 * 64 * 3))
        conn.close()


class NewYearTests(unittest.TestCase):
    """The New Year scenes and playlist.  They run off the (pretend) clock."""

    def tearDown(self):
        effects.set_pretend_time(None)

    def pretend(self, *when):
        effects.set_pretend_time(datetime.datetime(*when))

    def effect(self, name, w=64, h=8):
        cls = next(c for c in EFFECTS if c.name == name)
        return cls(w, h, rng=np.random.default_rng(4))

    def run_for(self, e, seconds, start=None):
        """Render ``seconds`` of frames, moving the pretend clock along with them."""
        f, t = None, 0.0
        while t < seconds:
            if start is not None:
                effects.set_pretend_time(start + datetime.timedelta(seconds=t))
            f = e.render(t, 1 / 30)
            t += 1 / 30
        return f

    def test_season_and_theme(self):
        self.assertFalse(effects.is_new_year_season(datetime.date(2026, 12, 26)))  # Boxing Day
        self.assertTrue(effects.is_new_year_season(datetime.date(2026, 12, 27)))
        self.assertTrue(effects.is_new_year_season(datetime.date(2027, 1, 1)))
        self.assertFalse(effects.is_new_year_season(datetime.date(2027, 1, 2)))
        self.assertEqual(theme_for(datetime.date(2026, 12, 20)), "christmas")
        self.assertEqual(theme_for(datetime.date(2026, 12, 31)), "newyear")

    def test_years_and_midnight_window(self):
        self.assertEqual(effects.new_year_years(datetime.datetime(2026, 12, 31, 23, 0)), (2026, 2027))
        self.assertEqual(effects.new_year_years(datetime.datetime(2027, 1, 1, 0, 5)), (2026, 2027))
        win = effects.midnight_window
        self.assertFalse(win(datetime.datetime(2026, 12, 31, 23, 57)))
        self.assertTrue(win(datetime.datetime(2026, 12, 31, 23, 58, 30)))
        self.assertTrue(win(datetime.datetime(2027, 1, 1, 0, 10)))
        self.assertFalse(win(datetime.datetime(2027, 1, 1, 0, 20)))
        self.assertFalse(win(datetime.datetime(2027, 6, 1, 12, 0)))

    def test_auto_theme_follows_the_date(self):
        self.pretend(2026, 12, 20, 18, 0)
        s = Show(64, 8, seed=1)
        self.assertEqual(s.playing, "christmas")
        self.assertEqual(s.effects["text"].text, "MERRY CHRISTMAS")
        self.pretend(2026, 12, 28, 18, 0)
        s = Show(64, 8, seed=1)
        self.assertEqual(s.playing, "newyear")
        self.assertEqual(s.current, NEW_YEAR_PLAYLIST[0][0])
        self.assertEqual(s.effects["text"].text, "HAPPY NEW YEAR")
        self.assertEqual(Show(64, 8, seed=1, text="HI ADAM", theme="newyear").effects["text"].text, "HI ADAM")
        with self.assertRaises(ValueError):
            Show(64, 8, theme="easter")

    def test_auto_theme_switches_when_the_playlist_comes_round(self):
        self.pretend(2026, 12, 26, 23, 59, 59)
        s = Show(64, 8, seed=1, playlist=None)
        self.assertEqual(s.playing, "christmas")
        s.playlist = [(s.playlist[0][0], 0.5)]  # a one-item playlist, so it comes round quickly
        self.pretend(2026, 12, 27, 0, 0, 5)
        for _ in range(30):
            s.render(0.0, 1 / 30)
        self.assertEqual(s.playing, "newyear")

    def test_countdown_takes_over_at_midnight(self):
        start = datetime.datetime(2026, 12, 31, 23, 58, 50)
        effects.set_pretend_time(start)
        s = Show(64, 8, seed=1, theme="newyear")
        self.assertNotEqual(s.current, "nycountdown")
        t = 0.0
        for _ in range(30 * 20):
            effects.set_pretend_time(start + datetime.timedelta(seconds=t))
            s.render(t, 1 / 30)
            t += 1 / 30
        self.assertEqual(s.current, "nycountdown")
        # a Christmas playlist is left alone
        effects.set_pretend_time(start + datetime.timedelta(seconds=30))
        c = Show(64, 8, seed=1, theme="christmas")
        for _ in range(60):
            c.render(0.0, 1 / 30)
        self.assertNotEqual(c.current, "nycountdown")

    def test_countdown_modes(self):
        e = self.effect("nycountdown")
        self.pretend(2026, 12, 29, 12, 0)
        e.render(0.0, 1 / 30)
        self.assertEqual(e.scroll[0], "3 SLEEPS TO 2027")
        self.pretend(2026, 12, 30, 12, 0)
        e.render(0.0, 1 / 30)
        self.assertEqual(e.scroll[0], "2 SLEEPS TO 2027")
        # the clock on New Year's Eve: something lit in the middle, nothing scrolling
        self.pretend(2026, 12, 31, 21, 30, 0)
        f = e.render(0.0, 1 / 30)
        self.assertGreater(float(f[:, 20:44].max()), 0.9)
        # the last ten seconds throw out a ring of sparks every second
        f = self.run_for(e, 3.0, datetime.datetime(2026, 12, 31, 23, 59, 54))
        self.assertGreater(len(e.sparks.p), 0)
        # after midnight: fireworks and HAPPY NEW YEAR 2027
        f = self.run_for(e, 4.0, datetime.datetime(2026, 12, 31, 23, 59, 59))
        self.assertTrue(e._celebrating)
        self.assertEqual(e.scroll[0], "HAPPY NEW YEAR 2027")
        self.assertGreater(float(f.max()), 0.5)

    def test_fireworks_burst(self):
        e = self.effect("fireworks")
        lit = 0
        t = 0.0
        for _ in range(30 * 6):
            f = e.render(t, 1 / 30)
            t += 1 / 30
            lit = max(lit, int((f.max(axis=2) > 0.5).sum()))
        self.assertGreater(lit, 15)  # proper bursts, not just a rocket
        self.assertGreater(len(e.p), 0)

    def test_rollover_rolls_the_year(self):
        self.pretend(2026, 12, 31, 20, 0)
        e = self.effect("rollover")
        self.assertEqual((e.old, e.new), ("2026", "2027"))
        self.pretend(2029, 12, 31, 20, 0)
        e.reset()
        self.assertEqual((e.old, e.new), ("2029", "2030"))  # two digits roll at once
        for _ in range(int((e.HOLD + e.ROLL + 0.2) * 30)):
            e.render(0.0, 1 / 30)
        self.assertTrue(e.burst)

    def test_champagne_pops_and_fits(self):
        for w, h in ((64, 8), (64, 16)):
            e = self.effect("champagne", w, h)
            self.assertIsNotNone(e.cheers, (w, h))
            self.assertLessEqual(e.bx + e.bw, e._text_x(e.cheers))  # text clear of the bottle
            for _ in range(int((e.SHAKE + 0.5) * 30)):
                e.render(0.0, 1 / 30)
            self.assertIsNotNone(e.cork)
            self.assertGreater(e.cork[0], e.mouth[0])  # the cork has flown

    def test_new_year_greetings_have_tall_glyphs(self):
        from ledmatrix import font_tall

        for g in NEW_YEAR_GREETINGS:
            self.assertTrue(set(g) <= set(_CHARS), g)
            tall = NEW_YEAR_GREETINGS_TALL.get(g, g)
            missing = {ch for ch in tall if ch != " " and ch not in font_tall.GLYPHS}
            self.assertFalse(missing, tall)

    def test_controller_theme(self):
        c = Controller(Show(64, 8, seed=1, theme="christmas"), Layout())
        c.apply({"theme": "newyear"})
        self.assertEqual(c.state()["theme"], "newyear")
        self.assertEqual(c.state()["playing"], "newyear")
        self.assertEqual(c.show.current, NEW_YEAR_PLAYLIST[0][0])
        with self.assertRaises(ValueError):
            c.apply({"theme": "easter"})


if __name__ == "__main__":
    unittest.main()
