"""Offline Truthy posting comparison. Standard library only. Emits no RDF terms."""
import argparse, bisect, csv, gzip, hashlib, heapq, io, json, re, stat, struct, sys
from collections import Counter, defaultdict
from contextlib import redirect_stderr
from pathlib import Path
if not __debug__:
    raise RuntimeError('Run without -O. Correctness checks are required.')
HERE = Path(__file__).resolve().parent
TSV = HERE / 'contextual-postings.tsv'
RECEIPTS = HERE / 'contextual-postings.jsonl'
TABLE_SHA = '467caba280a57919442c2cda888b1ea5c7127f16fdf49c4ba7fc6784e2ffc22f'
LOG_SHA = 'a43204b62f41def19a94e7a1da5b1074d8a4df61898db4a080e4c4a1b5ed360f'

def vint(value):
    assert value >= 0
    o = bytearray()
    while value > 127:
        o.append(128 | value & 127)
        value >>= 7
    o.append(value)
    return o

def number(src):
    x = 0
    for shift in range(0, 64, 7):
        b = src.read(1)[0]
        x |= (b & 127) << shift
        if b < 128:
            return x
    raise ValueError()

def sequence(ids):
    last = -1
    o = vint(len(ids))
    for i in ids:
        assert last < i <= 65535
        o += vint(i - last)
        last = i
    return o

def decode_ranks(src):
    last = -1
    result = []
    for _ in range(number(src)):
        last += number(src)
        assert last < 65536
        result.append(last)
    return result

def grams(s, k):
    return {s[i:i + k] for i in range(len(s) - k + 1)}

def section(entries, stats, kind):
    directory = bytearray()
    payload = bytearray()
    prev = b''
    for i, k in enumerate(sorted(entries)):
        if i % 32 == 0:
            directory += struct.pack('<I', len(payload))
            prev = b''
        key = k.encode()
        n = 0
        while n < len(prev) and n < len(key) and (prev[n] == key[n]):
            n += 1
        post = entries[k]
        payload += bytes([n, len(key) - n]) + key[n:] + vint(len(post)) + post
        prev = key
        stats[kind + '_post'] += len(post)
    out = struct.pack('<I', len(entries)) + directory + payload
    stats[kind + '_dir'] = len(out) - stats[kind + '_post']
    return out

def load(src):
    size = struct.unpack('<I', src.read(4))[0]
    starts = [struct.unpack('<I', src.read(4))[0] for _ in range((size + 31) // 32)]
    origin = src.tell()
    idx = {}
    for j in range(size):
        if j % 32 == 0:
            assert starts[j // 32] == src.tell() - origin
            key = b''
        match, suffix = src.read(2)
        key = key[:match] + src.read(suffix)
        idx[key.decode()] = src.read(number(src))
    return idx

def lookup(payload, pick, width, stats):
    assert pick is None and width == -1
    src = io.BytesIO(payload)
    result = set(decode_ranks(src))
    assert not src.read()
    stats.update(postings=1, bytesRead=len(payload), ranks=len(result))
    return result

class Direct:
    """Direct scalar keys with explicit shorter windows missing from all longer prefixes."""

    def __init__(self, labels, k):
        assert k in (4, 5) and len(labels) <= 65536 and all((len(s) <= 128 for s in labels))
        self.k = k
        self.n = len(labels)
        main, rev = (defaultdict(list), defaultdict(list))
        for rank, text in enumerate(labels):
            covered = set()
            for width in range(k, 2, -1):
                windows = grams(text, width)
                for g in windows - covered:
                    (main if width == k else rev)[g].append(rank)
                covered = {g[:-1] for g in windows}
        st = self.stats = Counter()
        hdr = struct.pack('<4sIBBBB', b'CX01' if k == 4 else b'CX05', self.n, 0, 21, 3, 32)
        first = section({g: sequence(ids) for g, ids in main.items()}, st, 'main')
        reverse = section({g: sequence(ids) for g, ids in rev.items()}, st, 'rev')
        self.blob = hdr + first + reverse
        st.update(total=len(self.blob), header=len(hdr))
        assert st['total'] == sum((st[x] for x in ('header', 'main_dir', 'main_post', 'rev_dir', 'rev_post')))
        src = io.BytesIO(self.blob[12:])
        self.main, self.rev = (load(src), load(src))
        assert not src.read(1) and self.main.keys() == main.keys() and (self.rev.keys() == rev.keys())
        self.dirs = [(sorted(d), d) for d in (self.main, self.rev)]

    def query(self, q, st, cap=None):
        if len(q) < 3:
            st['fallback'] += 1
            return set(range(self.n))
        if len(q) < self.k:
            result = set()
            for keys, posts in self.dirs:
                st['prefixSeeks'] += 1
                j = bisect.bisect_left(keys, q)
                while j < len(keys) and keys[j].startswith(q):
                    st['prefixKeys'] += 1
                    result.update(lookup(posts[keys[j]], None, -1, st))
                    j += 1
            return result
        need = sorted(grams(q, self.k))
        for g in need:
            st['directory'] += 1
            if g not in self.main:
                return set()
        result = None
        for g in sorted(need, key=lambda x: (len(self.main[x]), x))[:cap]:
            ids = lookup(self.main[g], None, -1, st)
            result = ids if result is None else result & ids
            if not result:
                break
        return result

def oracle(index, labels):
    for width in (3, 4, 5):
        actual = defaultdict(set)
        for i, s in enumerate(labels):
            for j in range(len(s) - width + 1):
                actual[s[j:j + width]].add(i)
        for g, t in actual.items():
            hits = index.query(g, Counter())
            assert t <= hits and (width > index.k or t == hits)
MODES = {'direct': 0, 'inline': 0, 'shared': 0, 'shared2': 2, 'shared4': 4}

def successor_set(chars):
    if len(chars) == 1 and ord(chars[0]) < 128:
        return bytes([128 + ord(chars[0])])
    return b'\x7f' + vint(len(chars)) + b''.join((vint(ord(ch)) for ch in chars))

def read_set(src, table):
    val = src.read(1)[0]
    if val >= 128:
        return chr(val - 128)
    if val < 127:
        return table[val]
    return ''.join((chr(number(src)) for _ in range(number(src))))

def encode(labels, mode):
    """Serialize a complete four-scalar extent and its short-query reverse lists."""
    assert len(labels) <= 65536 and max(map(len, labels)) <= 128
    mod = MODES[mode]
    rows = defaultdict(dict)
    rev = defaultdict(list)
    st = Counter()
    for rank, s in enumerate(labels):
        covered = set()
        for i in range(len(s) - 3):
            key = s[i:i + 4]
            covered.add(key[:3])
            value = rows[key]
            value[rank] = value.get(rank, 0) | (1 << i % mod if mod else 0)
        for g in grams(s, 3) - covered:
            rev[g].append(rank)
    cols = {}
    for g, byrank in rows.items():
        out = sequence(byrank)
        if mod:
            n = (mod * len(byrank) + 7) // 8
            masks = bytearray(n)
            for j, v in enumerate(byrank.values()):
                masks[j * mod // 8] |= v << j * mod % 8
                st['multiple'] += v.bit_count() > 1
            out += masks
            st['maskB'] += n
        cols[g] = bytes(out)
    del rows
    shared = {}
    if mode == 'direct':
        primary = cols
    else:
        pivots = defaultdict(list)
        for key in sorted(cols):
            pivots[key[:3]].append(key[-1])
        counts = Counter((''.join(v) for v in pivots.values()))
        if mode.startswith('shared'):
            savings = {s: n * (len(successor_set(s)) - 1) - len(successor_set(s)) for s, n in counts.items()}
            best = [s for s in sorted(counts, key=lambda x: (-savings[x], x)) if savings[s] > 0][:127]
            shared = {s: i for i, s in enumerate(best)}
        primary = {}
        for p, children in pivots.items():
            chars = ''.join(children)
            meta = bytearray()
            if chars in shared:
                meta.append(shared[chars])
                st['references'] += 1
            else:
                meta += successor_set(chars)
            values = [cols[p + ch] for ch in chars]
            if len(values) > 1 and len(set(values)) == 1:
                st['universal'] += 1
                meta.append(0)
                values = values[:1]
            else:
                for value in values[:-1]:
                    meta += vint(len(value))
            st['localB'] += len(meta)
            primary[p] = bytes(meta) + b''.join(values)
    table = b''.join((successor_set(s) for s in shared))
    header = struct.pack('<4sIBBBB', b'CX01' if mode == 'direct' else b'HR01', len(labels), len(shared), 21 if mode == 'direct' else mod, 3, 32)
    blob = header + table + section(primary, st, 'main') + section({k: sequence(v) for k, v in rev.items()}, st, 'rev')
    st.update(imageB=len(blob), tableB=len(table), sets=len(shared), columns=len(cols), pivots=len(primary))
    assert len(blob) == 12 + len(table) + sum((st[k] for k in ('main_dir', 'main_post', 'rev_dir', 'rev_post')))
    return (blob, st)

def admit(blob, limit):
    return Reader(blob) if len(blob) <= limit else None

class Restart:
    """Model a cold directory walk from an already chosen 32-key restart."""

    def __init__(self, d):
        self.keys = sorted(d)
        prev = b''
        self.cum = [0]
        for i, key in enumerate(self.keys):
            if i % 32 == 0:
                prev = b''
            raw = key.encode()
            n = 0
            while n < min(len(raw), len(prev)) and raw[n] == prev[n]:
                n += 1
            self.cum.append(self.cum[-1] + 2 + len(raw) - n + len(vint(len(d[key]))))
            prev = raw
        self.fences = self.keys[::32]

    def seek(self, key, st, prefix=False):
        start = max(0, bisect.bisect_right(self.fences, key) - 1) * 32
        stop = bisect.bisect_left(self.keys, key)
        if prefix:
            while stop < len(self.keys) and self.keys[stop].startswith(key):
                stop += 1
        stop = min(len(self.keys), stop + 1)
        st['outerRecords'] += stop - start
        st['outerB'] += 4 + self.cum[stop] - self.cum[start]

class Reader:
    """Read exact columns. Residues constrain possible starts but never prove a substring."""

    def __init__(self, blob):
        src = io.BytesIO(blob)
        magic, self.n, count, mod, k, restart = struct.unpack('<4sIBBBB', src.read(12))
        self.flat = magic == b'CX01'
        self.mod = 0 if self.flat else mod
        assert (self.flat or magic == b'HR01') and (k, restart) == (3, 32)
        self.table = [read_set(src, []) for i in range(count)]
        self.main = load(src)
        self.keys = sorted(self.main)
        self.rev = load(src)
        assert not src.read()
        self.nav = None

    def trace(self, st, name, reverse=False, prefix=False):
        if self.nav:
            self.nav[int(reverse)].seek(name, st, prefix)

    def family(self, p, st):
        st['probes'] += 1
        self.trace(st, p)
        if p not in self.main:
            return {}
        raw = self.main[p]
        src = io.BytesIO(raw)
        chars = read_set(src, self.table)
        if raw[0] < 127:
            st['tableLookups'] += 1
            st['tableRead'] += len(successor_set(chars))
        assert chars == ''.join(sorted(set(chars))) and chars
        if len(chars) > 1 and raw[src.tell()] == 0:
            src.read(1)
            st['headerRead'] += src.tell()
            return {ch: (p, raw, src.tell(), len(raw)) for ch in chars}
        lengths = [number(src) for _ in chars[:-1]]
        off = src.tell()
        st['headerRead'] += off
        out = {}
        for ch, length in zip(chars, lengths + [len(raw) - off - sum(lengths)]):
            assert length > 0
            out[ch] = (p + ch, raw, off, off + length)
            off += length
        return out

    def query(self, q, st, cap=None, unknown=frozenset()):
        if len(q) < 3:
            return set(range(self.n))
        todo = {}
        offsets = defaultdict(set)

        def keep(ref, i):
            name, raw, start, end = ref
            todo[name] = (raw, start, end)
            if self.mod:
                offsets[name].add(i % self.mod)
        short = len(q) == 3
        if short:
            if self.flat:
                st['probes'] += 1
                self.trace(st, q, prefix=True)
                j = bisect.bisect_left(self.keys, q)
                while j < len(self.keys) and self.keys[j].startswith(q):
                    g = self.keys[j]
                    keep((g, self.main[g], 0, len(self.main[g])), 0)
                    st['prefixKeys'] += 1
                    j += 1
            else:
                for ref in self.family(q, st).values():
                    keep(ref, 0)
            st['probes'] += 1
            self.trace(st, q, reverse=True)
            if q in self.rev:
                keep((q + '#reverse', self.rev[q], 0, len(self.rev[q])), 0)
        else:
            cache = {}
            for g in sorted(grams(q, 4)):
                if self.flat:
                    st['probes'] += 1
                    self.trace(st, g)
                    if g not in self.main:
                        return set(unknown)
                    ref = (g, self.main[g], 0, len(self.main[g]))
                else:
                    if g[:3] not in cache:
                        cache[g[:3]] = self.family(g[:3], st)
                    ref = cache[g[:3]].get(g[3])
                    if ref is None:
                        return set(unknown)
                keep(ref, 0)
            if self.mod:
                offsets.clear()
                for i in range(len(q) - 3):
                    offsets[cache[q[i:i + 3]][q[i + 3]][0]].add(i % self.mod)
        order = sorted(todo, key=lambda g: (todo[g][2] - todo[g][1], g))
        if not short:
            order = order[:cap]
        out = set() if short else None
        possible = {}
        for name in order:
            raw, start, end = todo[name]
            src = io.BytesIO(raw[start:end])
            ranks = decode_ranks(src)
            st.update(lists=1, rankRead=src.tell(), ranks=len(ranks))
            if short:
                out.update(ranks)
                continue
            if self.mod and len(q) > 4:
                mask = src.read()
                st['maskRead'] += len(mask)
                m = (1 << self.mod) - 1
                assert len(mask) == (len(ranks) * self.mod + 7) // 8
                new = {}
                for j, r in enumerate(ranks):
                    allowed = m if out is None else possible.get(r, 0)
                    v = mask[j * self.mod // 8] >> j * self.mod % 8 & m
                    assert v
                    for shift in offsets[name]:
                        allowed &= v >> shift | v << self.mod - shift
                    if allowed:
                        new[r] = allowed
                possible = new
                out = set(possible)
            else:
                out = set(ranks) if out is None else out.intersection(ranks)
            if not out:
                break
        return out | unknown

def check(idx, labels):
    for width in (3, 4, 5):
        oracle = defaultdict(set)
        for rank, text in enumerate(labels):
            for i in range(len(text) - width + 1):
                oracle[text[i:i + width]].add(rank)
        for g, t in oracle.items():
            ids = idx.query(g, Counter())
            assert ids >= t and (width == 5 or ids == t)
    for r, s in enumerate(labels):
        assert r in idx.query(s, Counter())


PINS = dict(
    source_sha256='f4c3ab256eea5b1469ddefedd6a79fb8390c5a5e991d9e7096f126fd4108fb86',
    source_bytes=9507368676, parsed=791860524, input_bytes=101829108681,
    sample_sha256='0e293680613b0ca5b8f5a8eeb4a9c23b95ddf864c7930f11671fede6fc6e96d4',
    sample_bytes=985692154, selected=79091011, output_bytes=10169906518,
    skipped=0, cutoff=(1 << 64) // 100,
    cSha='f3eec224af06c5b0f170254f5e40741eb68ed27f8a440b74945378ad1881a593',
)

def unique(pairs):
    result = dict(pairs)
    assert len(result) == len(pairs)
    return result

def identity(path):
    st = path.lstat()
    assert stat.S_ISREG(st.st_mode) and path.absolute() == path.resolve(strict=True)
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)

def file_hash(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def check_pins(info):
    for key, value in PINS.items():
        assert type(info.get(key)) is type(value) and info[key] == value, key

TARGET = 96 * 1024 * 1024
K = 2048
IDENTIFIERS = 'P528 P217 P214 P213 P227 P244 P345 P496 P1566 P698 P356 P268 P646 P212 P691'.split()
LABEL = b'<http://www.w3.org/2000/01/rdf-schema#label>'
PROPS = {b'<http://www.wikidata.org/prop/direct/' + key.encode() + b'>': key for key in IDENTIFIERS}
PROPS[LABEL] = 'label'
OBJ = re.compile(b'"((?:[^"\\\\]|\\\\.)*)"(@[A-Za-z0-9-]+|\\^\\^<http://www.w3.org/2001/XMLSchema#string>)?\\s*\\.\\s*')
ESC = re.compile('\\\\(u[0-9a-fA-F]{4}|U[0-9a-fA-F]{8}|.)')

def decode(m):
    v = m[1]
    return chr(int(v[1:], 16)) if len(v) > 1 else {'t': '\t', 'b': '\x08', 'n': '\n', 'r': '\r', 'f': '\x0c', '"': '"', "'": "'", '\\': '\\'}[v]

def digest(x):
    return hashlib.sha256(x).hexdigest()

class Bottom:
    """Lowest deterministic term hashes per predicate, retaining occurrence weights."""

    def __init__(self, n):
        self.n = n
        self.counts = {}
        self.heap = []

    def add(self, key):
        if key in self.counts:
            self.counts[key] += 1
            return
        h = -int.from_bytes(hashlib.sha256(('PP4-392\x00' + '\x00'.join(key)).encode()).digest(), 'big')
        if len(self.heap) == self.n:
            if h <= self.heap[0][0]:
                return
            del self.counts[heapq.heappop(self.heap)[1]]
        heapq.heappush(self.heap, (h, key))
        self.counts[key] = 1

    def terms(self):
        return [(s, lang, self.counts[s, lang]) for h, (s, lang) in sorted(self.heap, reverse=True)]

def extract(path, receipt):
    """Read only the pinned N-Triples layout. This is not a general RDF parser."""
    old = (identity(path), identity(receipt))
    assert 0 < old[1][2] < 8192
    raw = receipt.read_bytes()
    info = json.loads(raw, object_pairs_hook=unique)
    check_pins(info)
    assert old[0][2] == info['sample_bytes'] and file_hash(path) == info['sample_sha256']
    rows = defaultdict(lambda: Bottom(K))
    held = defaultdict(lambda: Bottom(768))
    counts = defaultdict(Counter)
    h = hashlib.sha256()
    n = lines = 0
    with gzip.open(path, 'rb') as f:
        carry = b''
        for i in range(96):
            chunk = f.read(1024 * 1024)
            assert len(chunk) == 1024 * 1024
            h.update(chunk)
            split = (carry + chunk).split(b'\n')
            carry = split.pop()
            for line in split:
                lines += 1
                off = n
                n += len(line) + 1
                if off < 8 * 1024 * 1024:
                    continue
                cols = line.split(b' ', 2)
                if len(cols) != 3 or cols[1] not in PROPS:
                    continue
                key = PROPS[cols[1]]
                match = OBJ.fullmatch(cols[2])
                counts[key]['seen'] += 1
                if not match:
                    counts[key]['other'] += 1
                    continue
                s = ESC.sub(decode, match[1].decode())
                lang = (match[2] or b'').decode()
                if not lang.startswith('@'):
                    lang = ''
                if not 1 <= len(s) <= 128:
                    counts[key]['length'] += 1
                    continue
                if off < 72 * 1024 * 1024:
                    rows[key].add((s, lang))
                    counts[key]['accepted'] += 1
                else:
                    held[key].add((s, lang))
                    counts[key]['held'] += 1
    assert n + len(carry) == TARGET and old == (identity(path), identity(receipt))
    record = dict(sample=info['sample_sha256'], manifest=digest(raw), prefix=h.hexdigest(),
                  bytes=TARGET, lines=lines, counts=counts)
    print(json.dumps(record, sort_keys=True), file=sys.stderr)
    return (rows, held)

def cases(data, held):
    labels = {s for s, _, _ in data}
    novel = [s for s, _, _ in held if s not in labels]
    out = []
    for group, pool in [('external', novel), ('positive', [s for s, _, _ in data])]:
        for k in (3, 4, 7):
            got = set()
            for s in pool:
                if len(s) < k:
                    continue
                i = (len(s) - k) // 2
                q = s[i:i + k]
                if q not in got:
                    got.add(q)
                    out.append((group, q))
                if len(got) == 32:
                    break
    assert out
    return out

class Extent:
    """One independently decodable block of up to 512 ranks."""

    def __init__(self, labels, mode):
        self.labels = labels
        self.mode = mode
        if mode == 'five':
            self.idx = Direct(labels, 5)
            oracle(self.idx, labels)
            self.blob = self.idx.blob
            self.nav = (Restart(self.idx.main), Restart(self.idx.rev))
        else:
            self.blob, _ = encode(labels, mode)
            self.idx = Reader(self.blob)
            check(self.idx, labels)
            self.idx.nav = (Restart(self.idx.main), Restart(self.idx.rev))

    def query(self, q, st):
        if self.mode == 'five':
            if len(q) < 5:
                for nav in self.nav:
                    nav.seek(q, st, prefix=True)
                st['probes'] += 2
            else:
                for g in sorted(grams(q, 5)):
                    self.nav[0].seek(g, st)
                    st['probes'] += 1
                    if g not in self.idx.main:
                        break
        return self.idx.query(q, st)

def panel(key, data, held, writer):
    """Build alternatives independently and simulate admission from encoded sizes."""
    labels = [s for s, _, _ in data]
    probes = cases(data, held)
    assert len(set(((s, l) for s, l, _ in data))) == len(labels)

    def pin(values):
        return digest(json.dumps(values, separators=(',', ':')).encode())
    record = dict(key=key, terms=len(data), spelling=len(set(labels)),
                  languages=len({l for _, l, _ in data if l}),
                  nonascii=sum(not s.isascii() for s in labels), weight=sum(w for _, _, w in data),
                  cohort=pin(data), requests=pin(probes), distinct=len({q for g, q in probes}),
                  novel=len({s for s, l, w in held} - set(labels)))
    print(json.dumps(record, sort_keys=True), file=sys.stderr)
    truth = [{i for i, t in enumerate(labels) if q in t} for _, q in probes]
    baseline = {}
    for mode in ('direct', 'shared', 'shared4', 'five'):
        chunks = [Extent(labels[i:i + 512], mode) for i in range(0, len(labels), 512)]
        header = 8 + 4 * len(chunks)
        need = header + sum((len(ch.blob) for ch in chunks))
        if mode == 'direct':
            limit = need
        prev = [set(range(len(labels))) for q in probes]
        for budget, cap in [('zero', 0), ('half', limit // 2), ('controller', limit), ('full', need)]:
            used = header
            funded = 0
            for ch in chunks:
                if used + len(ch.blob) > cap:
                    break
                used += len(ch.blob)
                funded += 1
            if funded == 0:
                used = 0
            assert used <= cap
            unknown = set(range(512 * funded, len(data)))
            totals = defaultdict(Counter)
            for j, (group, q) in enumerate(probes):
                v = Counter(queries=1)
                found = set(unknown)
                for off, ch in enumerate(chunks[:funded]):
                    found.update((off * 512 + r for r in ch.query(q, v)))
                t = truth[j]
                assert t <= found <= prev[j] and {i for i in found if q in labels[i]} == t
                prev[j] = found
                if len(q) <= 4:
                    assert found == t | unknown
                if budget == 'full':
                    if mode == 'direct':
                        baseline[j] = found
                    if mode == 'shared':
                        assert baseline[j] == found
                    assert found <= baseline[j]
                if budget == 'zero':
                    assert found == set(range(len(labels))) and (not v['probes'])
                v.update(ids=len(found), truth=len(t), weight=sum(data[i][2] for i in t),
                         extra=len(found - t),
                         innerB=sum(v[k] for k in ('rankRead', 'bytesRead', 'headerRead', 'tableRead', 'maskRead')))
                v['walkB'] = v['innerB'] + v['outerB']
                totals[group].update(v)
                totals['all'].update(v)
            for group, v in sorted(totals.items()):
                writer.writerow([key, len(data), mode, budget, cap, used, need, funded, len(unknown), group, *[v[k] for k in fields]])

fields = 'queries ids truth weight extra probes ranks innerB walkB'.split()

def replay(path, receipt):
    rows, held = extract(path, receipt)
    out = io.StringIO()
    eligible = (k for k in IDENTIFIERS if len(held[k].heap) >= 64 and len(rows[k].heap) >= 512)
    chosen = sorted(eligible, key=lambda k: (k not in ('P528', 'P217'), -len(rows[k].heap), k))[:3]
    assert chosen and len(rows['label'].heap) == K
    if 'P528' not in chosen and len(rows['P528'].heap) >= 256 and (len(held['P528'].heap) >= 64):
        chosen.append('P528')
    wr = csv.writer(out, delimiter='\t', lineterminator='\n')
    wr.writerow(['predicate', 'terms', 'mode', 'budget', 'cap', 'retained', 'need', 'funded', 'unknown', 'panel', *fields])
    for k in ['label', *chosen]:
        panel(k, rows[k].terms(), held[k].terms(), wr)
    return out.getvalue().encode()


def audit():
    """Check the frozen artifacts without an archive or database."""
    assert digest(TSV.read_text(encoding='ascii').encode()) == TABLE_SHA
    assert digest(RECEIPTS.read_text(encoding='ascii').encode()) == LOG_SHA
    receipt, *groups = [json.loads(line, object_pairs_hook=unique)
                        for line in RECEIPTS.read_text().splitlines()]
    assert receipt['bytes'] == TARGET and receipt['sample'] == PINS['sample_sha256']
    predicates = {item['key']: item['terms'] for item in groups}
    assert len(predicates) == 5 and sum(predicates.values()) == 5944
    modes = ('direct', 'shared', 'shared4', 'five')
    totals = defaultdict(Counter)
    with TSV.open(encoding='ascii') as f:
        rows = list(csv.DictReader(f, delimiter='\t'))
    index = {(r['predicate'], r['mode'], r['budget'], r['panel']):
             Counter({c: int(v) for c, v in r.items() if c not in ('predicate', 'mode', 'budget', 'panel')})
             for r in rows}
    assert len(index) == len(rows) == 240
    for p, n in predicates.items():
        for m in modes:
            for budget in ('zero', 'half', 'controller', 'full'):
                item = index[p, m, budget, 'all']
                assert item['terms'] == n and item['retained'] <= item['cap']
                assert item['unknown'] == max(0, n - 512 * item['funded'])
                assert item['ids'] == item['truth'] + item['extra']
                parts = index[p, m, budget, 'positive'] + index[p, m, budget, 'external']
                assert all(parts[c] == item[c] for c in fields)
                for panel_name in ('positive', 'external', 'all'):
                    r = index[p, m, budget, panel_name]
                    base = index[p, 'direct', 'full', panel_name]
                    assert all(r[c] == base[c] for c in ('truth', 'weight', 'queries'))
                    if budget == 'zero':
                        assert r['ids'] == n * r['queries'] and r['walkB'] == r['retained'] == 0
                    if budget == 'full':
                        assert r['unknown'] == 0 and r['retained'] == r['need']
                    else:
                        assert r['cap'] == index[p, 'direct', budget, panel_name]['cap']
                    totals[m, budget, panel_name].update(r)
    print('layout full_bytes half_candidates matched_candidates inner_bytes walk_bytes')
    for m in modes:
        complete = totals[m, 'full', 'all']
        assert complete['queries'] == 960 and complete['ids'] == complete['truth'] == 3347
        assert totals[m, 'full', 'external']['truth'] == 1301
        print(m, complete['need'], totals[m, 'half', 'all']['ids'],
              totals[m, 'controller', 'all']['ids'], complete['innerB'], complete['walkB'])


def synthetic():
    """Construct an independent tiny fixture without reading or writing RDF data."""
    assert not OBJ.fullmatch(b'"escaped"@en')
    assert OBJ.fullmatch(b'"d\\u0041t\\u0009a"@en .')
    assert ESC.sub(decode, r'd\u0041t\u0009a') == 'dAt\ta'
    for wrong in (dict(PINS, skipped=False), dict(PINS, sample_sha256='0' * 64)):
        try:
            check_pins(wrong)
        except AssertionError:
            pass
        else:
            raise AssertionError('bad manifest accepted')
    labels = ['abc', 'abcd', 'abcdXbcde', 'abcdXabcdef', 'abcxabcYabcZ', 'abcx', 'abcY', 'abcZ',
              'aaaaaa', 'abcdeXbcdef', 'abcde1234bcdef', 'a😀bcde', 'Ω12', 'Ω123']
    labels.extend('xyz' + chr(1000 + i) for i in range(200))
    for mode in MODES:
        blob, _ = encode(labels, mode)
        reader = Reader(blob)
        check(reader, labels)
        assert reader.query('abcxabcYabcZ', Counter()) >= {4}
        assert reader.query('abc', Counter()) >= {0}
        assert 3 in reader.query('abcdef', Counter())
        if reader.mod:
            assert 9 not in reader.query('abcdef', Counter())
            assert 10 in reader.query('abcdef', Counter())
        assert admit(blob, len(blob) - 1) is None
        assert admit(blob, len(blob)) is not None
        assert reader.query('zzz', Counter(), unknown={12}) == {12}
    out = io.StringIO()
    with redirect_stderr(io.StringIO()):
        panel('synthetic', [(str(i) + '猫abc', 'en', 2) for i in range(1100)],
              [(str(i) + '猊abc', 'en', 3) for i in range(128)], csv.writer(out))
    assert len(out.getvalue().splitlines()) == 48
    print('Synthetic controls passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gzip', type=Path, help='pinned whole-subject one-percent sample')
    parser.add_argument('--manifest', type=Path, help='defaults to one-sample.json beside the gzip')
    args = parser.parse_args()
    if args.manifest and not args.gzip:
        parser.error('--manifest requires --gzip')
    audit()
    synthetic()
    if args.gzip:
        path = args.gzip.expanduser().absolute()
        receipt = args.manifest.expanduser().absolute() if args.manifest else path.with_name('one-sample.json')
        capture = io.StringIO()
        with redirect_stderr(capture):
            result = replay(path, receipt)
        assert digest(result) == TABLE_SHA
        actual = [json.loads(line) for line in capture.getvalue().splitlines()]
        expected = [json.loads(line) for line in RECEIPTS.read_text().splitlines()]
        # Manifest whitespace and optional provenance may differ between copies.
        for entries in (actual, expected):
            del entries[0]['manifest']
        assert actual == expected
        print('Pinned archive replay matches all query, cohort and work receipts')
