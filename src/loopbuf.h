/* plinky-life - the generation ring, and what a loop length means in bars.

   Pure C. No Plinky API. Compiled directly by the desktop test harness.

   Conway is deterministic, so looping the palette is not a replay: restore one
   past generation and life_step_rule re-derives the identical future by
   itself. This ring exists only so a past generation can be named.

   What it stores is therefore the WHOLE of the simulation's state, not just
   the cells. life_respawn_apply(...) sprinkles cells back in from an xorshift
   stream, and life_respawn_tick(...) counts stalled generations to decide
   when. Restore the world without those two and a loop that ever triggers a
   respawn drifts instead of repeating - silently, and only sometimes, which is
   the worst way for it to be wrong.

   Depends on life.h for life_world_t, life_column_mask and life_respawn_t. */

/* The longest jump the panel offers. The ring needs two more slots than that:
   one for the generation just recorded, and one more because restoring also
   restores prev_world, which is the generation before the target. */
#define LOOP_MAX_LEN 32
#define LOOP_SLOTS   (LOOP_MAX_LEN + 2)

/* A world packs losslessly into 16 column masks - 32 bytes rather than 256,
   which is what makes a ring this deep affordable on the device. */
typedef struct {
    unsigned short col[LIFE_W];
    unsigned int rng;
    int stable_gens;
} loop_frame_t;

typedef struct {
    loop_frame_t frame[LOOP_SLOTS];
    int head;    /* slot holding the most recent generation */
    int count;   /* valid frames, saturating at LOOP_SLOTS */
} loop_buf_t;

static inline void loop_frame_set(loop_frame_t *f, const life_world_t *w,
                                  const life_respawn_t *r) {
    for (int x = 0; x < LIFE_W; ++x) f->col[x] = life_column_mask(w, x);
    f->rng = r->rng;
    f->stable_gens = r->stable_gens;
}

/* Mirrors life_column_mask: bit y of column x is row y. */
static inline void loop_frame_to_world(const loop_frame_t *f, life_world_t *w) {
    for (int x = 0; x < LIFE_W; ++x)
        for (int y = 0; y < LIFE_H; ++y)
            w->cell[y * LIFE_W + x] = (unsigned char)((f->col[x] >> y) & 1u);
}

static inline void loop_frame_to_respawn(const loop_frame_t *f, life_respawn_t *r) {
    r->rng = f->rng ? f->rng : 0x1234567u;   /* life_rand never accepts zero */
    r->stable_gens = f->stable_gens;
}

static inline void loop_buf_init(loop_buf_t *b) {
    b->head = 0;
    b->count = 0;
}

/* Called once per generation, always, whether or not a loop is engaged. That
   is what makes arming retroactive: by the time you press, the phrase you want
   is already stored. */
static inline void loop_record(loop_buf_t *b, const life_world_t *w,
                               const life_respawn_t *r) {
    b->head = b->count ? (b->head + 1) % LOOP_SLOTS : 0;
    loop_frame_set(&b->frame[b->head], w, r);
    if (b->count < LOOP_SLOTS) ++b->count;
}

/* `back` 0 is the most recently recorded generation, 1 the one before it.
   Returns 0 when the ring does not hold that much history, so a loop armed
   before enough generations have passed simply stays armed. */
static inline int loop_peek(const loop_buf_t *b, int back, loop_frame_t *out) {
    if (back < 0 || back >= b->count) return 0;
    *out = b->frame[((b->head - back) % LOOP_SLOTS + LOOP_SLOTS) % LOOP_SLOTS];
    return 1;
}

/* --- Locking ---------------------------------------------------------------

   What the loop does once per generation, kept here rather than in the panel so
   it runs on the desktop. */

enum {
    LOOP_STATE_OFF = 0,
    LOOP_STATE_ARMED,    /* waiting for the boundary that locks it */
    LOOP_STATE_LOCKED,   /* jumping back one length at every boundary */
    LOOP_STATE_RETAKE,   /* running free for one length, then locking on that */
};

/* Jump the world back `len` generations: the world, the respawn stream that
   decides when cells are sprinkled in, and prev_world (which may be NULL) so
   tie logic sees no seam. Returns 0, changing nothing, when the ring does not
   hold that much history yet.

   The newest frame was recorded BEFORE the jump. It is overwritten with what
   plays from here, because the next boundary jumps back `len` frames onto
   exactly this slot. Left as it was, that jump would land on this boundary's
   pre-jump world, the one already playing, and the loop would only take hold
   on every other boundary: twice its length. */
static inline int loop_jump(loop_buf_t *b, int len, life_world_t *w, life_respawn_t *r,
                            life_world_t *prev_world) {
    loop_frame_t target, before;
    if (!loop_peek(b, len, &target)) return 0;
    loop_frame_to_world(&target, w);
    loop_frame_to_respawn(&target, r);
    if (prev_world && loop_peek(b, len + 1, &before)) loop_frame_to_world(&before, prev_world);
    loop_frame_set(&b->frame[b->head], w, r);
    return 1;
}

/* Call once per generation, after stepping, with that generation's
   transport-derived index. Records unconditionally - that is what makes arming
   retroactive - then acts on a boundary. Returns the new state. */
static inline int loop_on_generation(loop_buf_t *b, int state, int len, unsigned int index,
                                     life_world_t *w, life_respawn_t *r,
                                     life_world_t *prev_world) {
    loop_record(b, w, r);
    if (len <= 0 || state == LOOP_STATE_OFF) return state;
    if (index % (unsigned int)len) return state;     /* not a boundary */

    switch (state) {
    case LOOP_STATE_ARMED:
        return loop_jump(b, len, w, r, prev_world) ? LOOP_STATE_LOCKED : LOOP_STATE_ARMED;
    case LOOP_STATE_LOCKED:
        loop_jump(b, len, w, r, prev_world);
        return LOOP_STATE_LOCKED;
    case LOOP_STATE_RETAKE:
        /* One length of free running is over, so the fresh material - and
           anything drawn during it - is now the loop. Nothing to restore this
           time; the next boundary jumps back onto exactly this. */
        return LOOP_STATE_LOCKED;
    default:
        return state;
    }
}

/* --- Phrase arithmetic ----------------------------------------------------

   The loop length is a count of GENERATIONS, never a note value. Its musical
   duration is derived from the generation rate, so this is a readout rather
   than an input - which is the whole reason a loop can never be set to a
   duration the generation clock cannot express.

   life_rate_t's numerator is steps per quarter note, so one generation lasts
   den/num quarter notes and a loop of `len` lasts len*den/num of them. */

#define LOOP_UNIT_BAR  0
#define LOOP_UNIT_BEAT 1

typedef struct {
    int num;    /* length as num/den of `unit`, reduced */
    int den;
    int unit;   /* LOOP_UNIT_BAR when it divides into whole bars, else BEAT */
} loop_phrase_t;

static inline int loop_gcd(int a, int b) {
    while (b) { int t = a % b; a = b; b = t; }
    return a < 0 ? -a : a;
}

static inline loop_phrase_t loop_phrase(int len, int rate_num, int rate_den) {
    loop_phrase_t p;
    int n = len * rate_den;        /* quarter notes, over rate_num */
    int d = rate_num < 1 ? 1 : rate_num;
    int g;

    if (n % (d * 4) == 0) {        /* whole bars - the label people want */
        p.num = n / (d * 4);
        p.den = 1;
        p.unit = LOOP_UNIT_BAR;
        return p;
    }

    g = loop_gcd(n, d);
    if (g < 1) g = 1;
    p.num = n / g;
    p.den = d / g;
    p.unit = LOOP_UNIT_BEAT;
    return p;
}
