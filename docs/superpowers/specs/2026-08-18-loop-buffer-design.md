# Loop buffer — design

**Date:** 2026-08-18
**Status:** implemented — see §11a for what changed on the way
**Branch:** `loop-buffer`

A rolling buffer of past generations, and a control that snaps the world back to one of them.
At a fixed length this turns the palette into a repeating phrase; the voices keep improvising
over it.

Originated in user feedback asking for a stored generation buffer that can jump back — "store
16 generations, process at 16ths, jump back to step 1 → 1 bar loops."

---

## 1. The idea in one paragraph

Conway is deterministic. Restore a past world into `world` and `life_step_rule` re-derives the
identical future by itself. So looping the palette does not require replaying stored
generations — it requires storing them only so we can pick one to jump back to, and then
letting the simulation do what it already does. One state restore per loop, and everything
downstream — notes, colours, play surface — re-derives exactly as it does today.

This is the same shape as the scale handling: keep the smallest possible authoritative state,
derive the rest.

---

## 2. Length is measured in generations

The loop length is a count of **generations**, never a note value.

`gen_rate` already picks the generation clock from `life_rates`. A loop of N generations is
therefore N × gen_rate long, and it is a musical phrase whenever N is a musical number:

| gen rate | N=4 | N=8 | N=16 |
|---|---|---|---|
| 1/16 | 1/4 | 1/2 | 1 bar |
| 1/4 | 1 bar | 2 bars | 4 bars |
| 1 bar | 4 bars | 8 bars | 16 bars |

This is the whole answer to "how do we make them musical phrases." A second control in note
values would be a second clock to keep in sync with the first, and would make combinations
like "8-bar generations, quarter-note loop" expressible when they are meaningless. Measured in
generations, that combination cannot be typed.

The musical duration is a **readout**, not an input: the help line computes it from
`life_rates[gen_rate]` and shows it live, so changing the generation rate visibly re-labels
the loop length.

Offered lengths: `OFF 1 2 3 4 6 8 12 16 24 32`. Eleven cells, matching the swing row's width.

---

## 3. Layout

The loop row goes **between swing and generation rate**, which moves swing up one row.

```
row  9: swing      0..100 in tens          (moved from row 10)
row 10: loop       OFF 1 2 3 4 6 8 12 16 24 32   (new)
row 11: gen rate   32nd .. 8BAR            (unchanged)
row 12: rule       (unchanged)
row 13: voice edit (unchanged)
row 14: mute/solo  (unchanged)
row 15: clear/seed/freeze/step (unchanged)
```

Loop length sits next to generation rate because you read the two together — "16 generations,
at 1/16" — and the loop's help line quotes the rate. Swing is the odd one out in this block
anyway: it is a feel control applied to the voices, and the world stays straight.

This follows the principle already stated at `life.cpp:2208`: the world's own controls live
together on the action page rather than in the settings pages.

Swing appears in exactly four parallel places — `is_action` (`life.cpp:2199`), `action_colour`
(2212), `action_help` (2237), `do_action` (2254) — and `swing_index()` is coordinate-free.
Nothing in the save format or CC map keys off the row, so the move is one line in each.

**Cost, accepted:** rows 9–15 is seven of sixteen world rows occluded on the action page,
leaving the bottom nine scale degrees visible. This page is not where you draw; the grid page
is unchanged.

---

## 4. Arming: when the loop actually takes hold

Generations are not free-running. `gen_div.update(raw_phase, ...)` (`life.cpp:2012`) is driven
by `get_clock_phase()` (1979), the transport's absolute quarter-note phase. "Generation N since
transport start" is therefore a fixed musical position. With LOOP=16 at 1/16, every 16th
generation *is* a bar line. The boundary already exists; this feature only has to respect it.

**So the loop arms and takes hold at the next boundary — it does not engage immediately.**

Engaging immediately would mean pressing at generation 20 with LOOP=16 gives a loop spanning
generations 4–20: exactly one bar long, but starting on beat 2, permanently offset against the
transport, any external gear, and the swing. Alignment costs a few generations of waiting once;
misalignment costs for as long as the loop runs.

Because the ring is always recording, there is no penalty for arming early or late. **What you
get when it locks is the phrase you just played, not the one you are about to play.** You press
because you liked what you heard.

- Changing length while armed or locked re-arms at the next boundary of the **new** length.
- `OFF` disengages **immediately** — leaving a loop needs no alignment.
- Transport stopped: no phase, so no boundaries, so the loop does nothing. Consistent with the
  world only advancing via the single-step pad when stopped (`life.cpp:1995`).

---

## 5. Pad states

One row is the entire looper.

| Pad appearance | State | A tap does |
|---|---|---|
| dim | not the current length | set length, arm |
| slow blink | armed, waiting for the boundary | disarm |
| solid | locked and looping | **re-take** — unlock, run free one length, re-lock |
| fast blink | re-taking, running free | cancel, snap back to the previous loop |

**Re-take** needs care. While locked, the last N generations *are* the loop, so "grab the last
N" would hand back the same loop. Tapping the lit pad therefore means: release the loop, let
the world run free for one length — including anything drawn during it — and lock onto that at
the next boundary. The world audibly escapes for exactly one loop length, so the gesture is
heard, not silent.

This means **you can never be stuck in a loop**: the escape from any loop is one tap on the pad
that is already lit.

Tapping a *different* length pad is distinct and obvious — change the phrase length, re-arm,
fresh capture at the new length's boundary.

**New idiom, deliberately.** On swing, gen rate and rule, tapping the lit value is a no-op
(`life.cpp:2254`). This row alone gives it meaning, because the row is a looper and loopers work
this way. The help line must say so: `"loop 16 generations - 1 bar at this rate; tap again for
a new take"`.

---

## 6. What resets, and what does not

**The jump restores the world and nothing else.** This is what keeps a fixed loop from being a
fixed performance.

Restored:

- `world` — the palette itself.
- `respawn.rng` — the xorshift state (`life.cpp:164`). Without it the loop is not reproducible
  whenever `life_respawn_apply` fires inside the window.
- `prev_world` — see §7; needed so tie logic does not see one generation of nonsense at the seam.

**Not restored, deliberately:**

- **Playheads** (`trav[v]`). Four voices walk columns at independent rates. A 16-generation
  world read by a playhead on a different divisor phases against it — the palette repeats, the
  reading of it does not. This alone gives long cycles from a short loop.
- **Note chance** (`chance[v]`). `chance_should_fire` (`life.cpp:1928`) already means the same
  cell fires or does not from pass to pass. Any PROB below 100 makes a fixed world play
  differently every time round.
- **Ties, ratchets, conditionals** — same reasoning, they carry their own state across the seam.
- **Held notes.** No forced release on the jump; the voice layer expires them normally.

The result is a locked chord progression being improvised over, rather than a tape loop.

**Drawn cells are wiped by the next jump.** Drawing during a locked loop perturbs the current
pass audibly and then the world snaps back. To commit an edit, re-take (§5). Reset is the right
default precisely because it is recoverable in one tap, whereas absorb-everything is not.

---

## 7. Storage

`life_world_t` is 256 bytes (`unsigned char cell[256]`), but a world packs losslessly into
16 × `uint16_t` column masks — **32 bytes per generation** — and `life_column_mask`
(`life.cpp:65`) already produces exactly that representation.

The ring must hold the longest offered length plus the current generation: **33 entries**.

```
33 × (32 bytes packed world + 4 bytes rng state)  ≈  1.2 KB
```

`prev_world` needs no separate storage: at restore it is the ring entry one before the target.

The ring records on every `step_generation()`, always, whether or not a loop is engaged. That
is what makes arming retroactive and free.

---

## 8. Seeks

`has_transport_just_seeked()` is already consulted at `life.cpp:2022`, and a seek jumps the
phase. **The generation index must be derived from `raw_phase`, not incremented by hand** —
otherwise a seek desynchronises the loop grid from the bar grid permanently, and there is no
way back short of stopping the transport. Cheap to get right now, expensive to retrofit.

On seek the ring contents no longer correspond to the new position. Simplest correct behaviour:
treat a seek as disarming the loop back to free-running, and let the player re-arm. This is
consistent with the existing `LIFE_MAX_CATCHUP` cap, which already refuses to reconstruct
history after a large jump.

**Resolved.** Nothing needed inventing. `clock_divider_t::step_index()`
(`harness/plinky_stubs.h:92`) is the expression, and its body is transcribed from `llm.txt`
rather than approximated — the stub says so in its own comment. `src/panel.cpp` already used
it to re-derive a playhead after a seek, so this is the established precedent in this codebase,
not a fresh inference about the API. The implementation calls `gen_div.step_index()` once per
tick and derives each generation's index from it.

---

## 9. Persistence and CC

- **Loop length persists** with the other prefs via the `FIELD(...)` macro (`life.cpp:3549`),
  and is range-checked on load like `v_rate` is at 1647.
- **Armed / locked / re-taking state does not persist.** It is transport state, not a setting.
  A patch loads with the length set and the loop disengaged.
- **CC control is out of scope for v1.** The CC index scheme (`cc_from_index`, `life.cpp:3449`)
  would accept it, but the arming semantics over CC need their own thought — particularly what
  a repeated identical CC value means, given that a repeated *tap* means re-take.

---

## 10. Testing

The ring, the packing, and the jump are pure and belong in the desktop harness alongside the
existing world and scale tests. Specifically:

1. **Pack round-trip** — `world → packed → world` is the identity for random worlds.
2. **Determinism** — restore a world plus rng state, step N generations, and the result is
   bit-identical to the original run of those N generations. This is the assumption the whole
   feature rests on and it should fail loudly if a future rule change breaks it.
3. **Respawn inside the window** — same test with `respawn_floor` set high enough that
   `life_respawn_apply` fires, proving the rng snapshot is doing its job.
4. **Ring wraparound** — a jump back of 32 after more than 33 recorded generations lands on the
   right state.
5. **Boundary arithmetic** — given a phase and a rate, the next boundary for each offered
   length is where it should be, including immediately after a seek.

The pad state machine (§5) is UI and is verified by hand on the instrument.

---

## 11. Cut from v1

**The progressive loop.** The original feedback described jumping back fewer generations than
you play, so the window crawls forward and keeps eating new material — "1 bar that repeats from
the second quarter note and adds 4 frames at the end." This falls out of the same mechanic with
one extra control (jump distance separate from jump interval), and the ring already stores what
it needs.

It is cut from v1 because re-take (§5) answers the same underlying worry — being stuck with a
frozen palette — using a control that already exists, and because a second number next to LOOP
is exactly the kind of thing to add once the first one has been played rather than before.

---

## 11a. Deviations from this design

**Cancelling a re-take re-arms rather than restoring the previous loop.** §5 said cancel
"snaps back to the previous loop". Once the world has run free, the old loop's frames may have
aged out of the ring, so restoring it is not reliably possible — the ring is only two slots
deeper than the longest loop. Cancel therefore returns to ARMED, which re-locks at the next
boundary onto the last N generations. The gesture still abandons the take; it just does not
rewind.

**A seek disarms to ARMED rather than to OFF.** §8 proposed dropping back to free-running and
making the player re-arm by hand. Returning to ARMED instead re-locks on the next boundary at
the new position, which is the same intent with one less gesture — the loop is not silently
lost, it re-establishes itself on the grid.

**The ring stores `stable_gens` as well as the rng.** §6 listed `respawn.rng` as the state a
restore must carry. That is not sufficient: `life_respawn_tick` counts consecutive stalled
generations to decide *when* to sprinkle, so restoring the stream without the counter changes
the timing of the next respawn. Both live in `loop_frame_t`. The determinism guard in
`harness/tests.c` fails if either is dropped, which is how this was caught.

---

## 12. Risks

- **The determinism assumption.** If any future rule or respawn change introduces state not
  captured by `world` + `rng`, loops silently stop repeating. Test 2 in §10 is the guard, and
  it must be written before the feature, not after.
- **The seam.** One generation after each jump, tie and ratchet state refers to a world that no
  longer follows. §6 accepts this for ratchets and conditionals; `prev_world` is restored
  specifically because ties were audibly wrong without it.
- **Row occlusion.** Seven of sixteen world rows hidden on the action page (§3). If this reads
  worse in the hand than on paper, the fallback is moving swing to a settings page rather than
  giving up the loop row.
