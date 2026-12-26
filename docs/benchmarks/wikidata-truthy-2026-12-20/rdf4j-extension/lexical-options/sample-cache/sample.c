/* One pass over previously validated Wikidata Truthy N-Triples. No object decoding.
 * Select complete subjects, including nonadjacent occurrences. Copy exact records.
 * This is a framing and subject scanner, not an RDF validator. */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHUNK (1u << 20)
#define MAX_LINE (64u << 20)
static unsigned char buf[CHUNK], *pending;
static size_t used, capacity;
static uint64_t records, selected, input_bytes, output_bytes, skipped;

static void fail(const char *reason) {
    fprintf(stderr, "after %" PRIu64 " records: %s\n", records, reason);
    exit(2);
}

static uint64_t step(uint64_t h, unsigned char c) {
    return (h ^ c) * UINT64_C(1099511628211);
}

static uint64_t escaped(uint64_t h, const unsigned char **pos, const unsigned char *end) {
    const unsigned char *p = *pos;
    if (p == end || (*p != 'u' && *p != 'U')) fail("bad subject escape");
    int n = *p++ == 'u' ? 4 : 8;
    if (end - p < n) fail("short subject escape");
    unsigned x = 0;
    while (n--) {
        unsigned c = *p++;
        if (c >= '0' && c <= '9') x = 16*x + c - '0';
        else if ((c|32) >= 'a' && (c|32) <= 'f') x = 16*x + (c|32) - 'a' + 10;
        else fail("bad subject escape hex");
    }
    *pos = p;
    if (x > 0x10ffff || (x >= 0xd800 && x <= 0xdfff)) fail("invalid subject scalar");
    if (x < 128) return step(h, x);
    if (x < 2048) h = step(h, 0xc0 | (x >> 6));
    else {
        if (x < 65536) h = step(h, 0xe0 | (x >> 12));
        else {
            h = step(h, 0xf0 | (x >> 18));
            h = step(h, 0x80 | ((x >> 12) & 63));
        }
        h = step(h, 0x80 | ((x >> 6) & 63));
    }
    return step(h, 0x80 | (x & 63));
}

static int space(unsigned c) { return c == ' ' || c == '\t'; }

static void record(const unsigned char *s, size_t len) {
    if (len > MAX_LINE) fail("record too long");
    const unsigned char *p = s, *end = s + len;
    while (end > p && (end[-1] == '\r' || end[-1] == '\n')) end--;
    if (input_bytes == 0 && end-p >= 3 && !memcmp(p,"\xef\xbb\xbf",3)) p += 3;
    input_bytes += len;
    while (p < end && space(*p)) p++;
    if (p == end || *p == '#') { skipped++; return; }
    uint64_t h = UINT64_C(14695981039346656037) ^ UINT64_C(6662320);
    if (*p == '<') {
        h = step(h, *p++);
        while (p < end && *p != '>') {
            unsigned char c = *p++;
            if (c == '<' || c <= 32) fail("unsupported IRI subject");
            h = c == '\\' ? escaped(h, &p, end) : step(h,c);
        }
        if (p == end) fail("unterminated IRI");
        p++;
    } else if (end-p >= 3 && p[0] == '_' && p[1] == ':') {
        h = step(h, '_');
        p += 2;
        const unsigned char *begin = p;
        while (p < end && !space(*p) && *p != '<') h = step(h,*p++);
        if (p == begin || p[-1] == '.') fail("bad blank node");
    } else fail("unknown subject");
    while (p < end && space(*p)) p++;
    if (p == end || *p != '<') fail("missing predicate");
    records++;
    h = (h ^ (h >> 30)) * UINT64_C(0xbf58476d1ce4e5b9);
    h = (h ^ (h >> 27)) * UINT64_C(0x94d049bb133111eb);
    h ^= h >> 31;
    if (h < UINT64_C(1844674407370955161)) {
        if (fwrite(s, 1, len, stdout) != len) fail("write failed");
        output_bytes += len;
        selected++;
    }
}

static void piece(const unsigned char *p, size_t n, int complete) {
    if (used == 0 && complete) { record(p,n); return; }
    if (n > MAX_LINE-used) fail("record too long");
    if (used+n > capacity) {
        capacity = capacity ? capacity : CHUNK;
        while (capacity < used+n) capacity *= 2;
        pending = realloc(pending,capacity);
        if (!pending) fail("allocation failed");
    }
    if (n) memcpy(pending+used,p,n);
    used += n;
    if (complete && used) { record(pending,used); used = 0; }
}

int main(void) {
    size_t n;
    setvbuf(stdout,NULL,_IOFBF,CHUNK);
    while ((n = fread(buf,1,sizeof buf,stdin)) != 0) {
        const unsigned char *p = buf, *end = buf+n;
        if (memchr(p,0,n)) fail("embedded NUL");
        if (used && pending[used-1] == '\r' && *p != '\n') piece(p,0,1);
        const unsigned char *cr = memchr(p,'\r',n);
        while (p < end) {
            const unsigned char *stop = cr ? cr : end;
            const unsigned char *lf = memchr(p,'\n',(size_t)(stop-p));
            if (lf) { piece(p,(size_t)(lf+1-p),1); p = lf+1; }
            else if (cr) {
                const unsigned char *next = cr+1;
                if (next < end && *next == '\n') next++;
                piece(p,(size_t)(next-p),cr+1 < end);
                p = next;
                cr = memchr(p,'\r',(size_t)(end-p));
            } else { piece(p,(size_t)(end-p),0); break; }
        }
    }
    if (ferror(stdin)) fail("read failed");
    if (used) record(pending,used);
    free(pending);
    if (fflush(stdout)) fail("flush failed");
    fprintf(stderr, "{\"parsed\":%" PRIu64 ",\"selected\":%" PRIu64
            ",\"skipped\":%" PRIu64 ",\"input_bytes\":%" PRIu64
            ",\"output_bytes\":%" PRIu64 "}\n",
            records,selected,skipped,input_bytes,output_bytes);
    return 0;
}
