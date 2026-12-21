/* Optional host-side pacing for isolated Wine replay tests (after th08's
 * scripts/replay-clock.c). Only CLOCK_MONOTONIC_RAW (Wine's QPC source) is
 * scaled, and only while the gate file exists; the tracer removes the gate
 * during TH10 stage loading so the loader thread sees ordinary pacing.
 * Switching rebases the scaled clock, so time stays monotonic.
 * Build: gcc -m32 -shared -fPIC -nostdlib -O2 replay-clock.c -o replay-clock.so
 */
typedef long long i64;
struct time64 { i64 seconds; i64 nanoseconds; };
extern void *dlsym(void *, const char *);
extern char *getenv(const char *);
extern long strtol(const char *, char **, int);
extern int access(const char *, int);

static i64 ns(const struct time64 *t) { return t->seconds * 1000000000LL + t->nanoseconds; }

int __clock_gettime64(int clock_id, struct time64 *value)
{
    static int (*real_clock)(int, struct time64 *);
    static const char *gate;
    static long rate;
    static int initialized, active;
    static i64 base_real, base_scaled, last;
    int result, want;
    i64 now, scaled;
    if (!real_clock)
        real_clock = dlsym((void *)-1, "__clock_gettime64");
    result = real_clock(clock_id, value);
    if (result || clock_id != 4)
        return result;
    now = ns(value);
    if (!initialized) {
        const char *setting = getenv("TH10_REPLAY_CLOCK_RATE");
        gate = getenv("TH10_REPLAY_CLOCK_GATE");
        rate = setting ? strtol(setting, (char **)0, 10) : 1;
        if (rate < 1 || rate > 1024)
            rate = 1;
        base_real = base_scaled = last = now;
        initialized = 1;
    }
    want = rate != 1 && (!gate || !access(gate, 0));
    scaled = base_scaled + (now - base_real) * (active ? rate : 1);
    if (want != active) {
        base_real = now;
        base_scaled = scaled;
        active = want;
    }
    if (scaled < last)
        scaled = last;
    last = scaled;
    /* No 32-bit libgcc here: avoid 64-bit division (x87 conversion is inline). */
    value->seconds = (i64)((double)scaled * 1e-9);
    value->nanoseconds = scaled - value->seconds * 1000000000LL;
    while (value->nanoseconds < 0) { value->nanoseconds += 1000000000LL; --value->seconds; }
    while (value->nanoseconds >= 1000000000LL) { value->nanoseconds -= 1000000000LL; ++value->seconds; }
    return result;
}
