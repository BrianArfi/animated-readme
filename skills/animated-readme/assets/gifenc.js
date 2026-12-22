// A small GIF encoder that runs inside the headless browser, so no ffmpeg is needed.
// One global palette (flat colours exactly, the rest by median cut and a few k-means rounds),
// nearest colour with a cache, only the changed rectangle per frame with unchanged pixels
// transparent, and LZW.
// No dithering: the scenes are flat artwork.
//   GIFENC.start(width, colors); await GIFENC.add(pngBase64) per unique frame; GIFENC.palette();
//   await GIFENC.frame(id, centiseconds) per frame; n = GIFENC.finish(); GIFENC.chunk(from, len)
window.GIFENC = (() => {
  const BIN = 1 << 18;                       // 6 bits per channel
  let width, height, colors, images, count, sr, sg, sb, exact, seen, pal, ncol, clear, cache, out, prev, pending, ctx;
  const table = new Uint16Array(1 << 20);    // LZW: (code << 8 | index) to the next code

  function start(w, c) {
    width = w; height = 0; colors = Math.max(2, Math.min(256, c)); images = [];
    count = new Float64Array(BIN); sr = new Float64Array(BIN); sg = new Float64Array(BIN); sb = new Float64Array(BIN);
    exact = new Map(); seen = 0;
    out = new Bytes(); prev = null; pending = null;
  }

  async function pixels(blob) {
    const bmp = await createImageBitmap(blob);
    if (!height) {
      height = Math.max(1, Math.round(bmp.height * width / bmp.width));
      const canvas = new OffscreenCanvas(width, height);
      ctx = canvas.getContext('2d', { willReadFrequently: true });
      ctx.imageSmoothingEnabled = true;
      ctx.imageSmoothingQuality = 'high';
    }
    ctx.drawImage(bmp, 0, 0, width, height);
    bmp.close();
    return ctx.getImageData(0, 0, width, height).data;
  }

  async function add(b64) {
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const blob = new Blob([bytes], { type: 'image/png' });
    const id = images.push(blob) - 1;
    const px = await pixels(blob);
    // Every third pixel, with a moving start, sees every part of the picture over a few frames.
    for (let i = (id % 3) * 4; i < px.length; i += 12) {
      const k = ((px[i] >> 2) << 12) | ((px[i + 1] >> 2) << 6) | (px[i + 2] >> 2);
      count[k]++; sr[k] += px[i]; sg[k] += px[i + 1]; sb[k] += px[i + 2];
    }
    // Flat areas: the same colour three times in a row. Counted exactly, not per bin.
    for (let i = (id % 5) * 4; i + 8 < px.length; i += 20) {
      const c = (px[i] << 16) | (px[i + 1] << 8) | px[i + 2];
      if (px[i + 4] === px[i] && px[i + 5] === px[i + 1] && px[i + 6] === px[i + 2]
        && px[i + 8] === px[i] && px[i + 9] === px[i + 1] && px[i + 10] === px[i + 2]) {
        exact.set(c, (exact.get(c) || 0) + 1);
      }
      seen++;
    }
    return id;
  }

  function palette() {
    // Flat colours that cover at least 1 pixel in 2,000 keep their exact value, up to 40% of the palette.
    const flat = [...exact].filter(e => e[1] >= seen / 2000).sort((a, b) => b[1] - a[1] || a[0] - b[0])
      .slice(0, Math.floor(colors * 0.4)).map(e => [e[0] >> 16, (e[0] >> 8) & 255, e[0] & 255]);
    const pts = [];
    for (let k = 0; k < BIN; k++) {
      const n = count[k];
      // A power below 1 keeps small accent colours from losing to the large flat areas.
      if (!n) continue;
      const c = [sr[k] / n, sg[k] / n, sb[k] / n];
      if (flat.length && far(flat[nearestOf(flat, c[0], c[1], c[2])], c) < 27) continue;
      pts.push({ c, w: Math.pow(n, 0.6), n });
    }
    const want = Math.max(1, colors - 1 - flat.length);      // one index is kept for "unchanged"
    const stats = list => {
      let w = 0; const m = [0, 0, 0], v = [0, 0, 0];
      for (const p of list) { w += p.w; for (let a = 0; a < 3; a++) m[a] += p.c[a] * p.w; }
      for (let a = 0; a < 3; a++) m[a] /= w;
      for (const p of list) for (let a = 0; a < 3; a++) v[a] += p.w * (p.c[a] - m[a]) ** 2;
      const axis = v[0] > v[1] ? (v[0] > v[2] ? 0 : 2) : (v[1] > v[2] ? 1 : 2);
      return { list, mean: m, w, axis, err: list.length > 1 ? v[0] + v[1] + v[2] : 0 };
    };
    const boxes = [stats(pts.length ? pts : [{ c: [0, 0, 0], w: 1, n: 1 }])];
    while (boxes.length < want) {
      let best = 0;
      for (let i = 1; i < boxes.length; i++) if (boxes[i].err > boxes[best].err) best = i;
      const box = boxes[best];
      if (box.err <= 0) break;
      const a = box.axis;
      box.list.sort((p, q) => p.c[a] - q.c[a]);
      let acc = 0, cut = 0;
      while (cut < box.list.length - 1 && acc + box.list[cut].w <= box.w / 2) acc += box.list[cut++].w;
      cut = Math.max(1, cut);
      boxes[best] = stats(box.list.slice(0, cut));
      boxes.push(stats(box.list.slice(cut)));
    }
    let cents = boxes.map(b => b.mean.slice());
    for (let round = 0; round < 4; round++) {
      const sum = cents.map(() => [0, 0, 0, 0]);
      for (const p of pts) {
        const i = nearestOf(cents, p.c[0], p.c[1], p.c[2]);
        const s = sum[i];
        s[0] += p.c[0] * p.w; s[1] += p.c[1] * p.w; s[2] += p.c[2] * p.w; s[3] += p.w;
      }
      cents = sum.map((s, i) => s[3] ? [s[0] / s[3], s[1] / s[3], s[2] / s[3]] : cents[i]);
    }
    if (pts.length || !flat.length) cents = flat.concat(cents); else cents = flat;
    ncol = cents.length;
    clear = ncol;                            // the transparent index
    pal = cents.map(c => c.map(Math.round));
    cache = new Int16Array(1 << 24);         // exact colour to index + 1
    header();
    return ncol;
  }

  const far = (p, q) => 2 * (p[0] - q[0]) ** 2 + 4 * (p[1] - q[1]) ** 2 + 3 * (p[2] - q[2]) ** 2;

  function nearestOf(list, r, g, b) {
    let best = 0, d = Infinity;
    for (let i = 0; i < list.length; i++) {
      const c = list[i];
      const e = 2 * (c[0] - r) ** 2 + 4 * (c[1] - g) ** 2 + 3 * (c[2] - b) ** 2;
      if (e < d) { d = e; best = i; }
    }
    return best;
  }

  function Bytes() {
    this.buf = new Uint8Array(1 << 20); this.n = 0;
  }
  Bytes.prototype.byte = function (b) {
    if (this.n === this.buf.length) {
      const bigger = new Uint8Array(this.n * 2); bigger.set(this.buf); this.buf = bigger;
    }
    this.buf[this.n++] = b;
  };
  Bytes.prototype.word = function (v) { this.byte(v & 255); this.byte((v >> 8) & 255); };
  Bytes.prototype.text = function (s) { for (const c of s) this.byte(c.charCodeAt(0)); };

  const depth = () => Math.max(1, Math.ceil(Math.log2(ncol + 1)));

  function header() {
    const bits = depth();
    out.text('GIF89a'); out.word(width); out.word(height);
    out.byte(0x80 | (7 << 4) | (bits - 1)); out.byte(0); out.byte(0);
    for (let i = 0; i < (1 << bits); i++) {
      const c = pal[i] || [0, 0, 0];
      out.byte(c[0]); out.byte(c[1]); out.byte(c[2]);
    }
    out.byte(0x21); out.byte(0xFF); out.byte(11); out.text('NETSCAPE2.0');
    out.byte(3); out.byte(1); out.word(0); out.byte(0);
  }

  async function frame(id, cs) {
    const px = await pixels(images[id]);
    const n = width * height;
    const idx = new Uint8Array(n);
    for (let i = 0, j = 0; i < n; i++, j += 4) {
      const key = (px[j] << 16) | (px[j + 1] << 8) | px[j + 2];
      let v = cache[key];
      if (!v) v = cache[key] = nearestOf(pal, px[j], px[j + 1], px[j + 2]) + 1;
      idx[i] = v - 1;
    }
    if (!prev) {
      flush();
      pending = { x: 0, y: 0, w: width, h: height, data: idx.slice(), cs, clear: false };
      prev = idx;
      return;
    }
    let x0 = width, y0 = height, x1 = -1, y1 = -1;
    for (let y = 0, i = 0; y < height; y++) {
      for (let x = 0; x < width; x++, i++) {
        if (idx[i] !== prev[i]) {
          if (x < x0) x0 = x;
          if (x > x1) x1 = x;
          if (y < y0) y0 = y;
          y1 = y;
        }
      }
    }
    if (x1 < 0) { pending.cs += cs; return; }   // nothing moved: the frame before stays longer
    const w = x1 - x0 + 1, h = y1 - y0 + 1;
    const data = new Uint8Array(w * h);
    for (let y = 0, k = 0; y < h; y++) {
      for (let x = 0, i = (y + y0) * width + x0; x < w; x++, i++, k++) {
        data[k] = idx[i] === prev[i] ? clear : idx[i];
      }
    }
    flush();
    pending = { x: x0, y: y0, w, h, data, cs, clear: true };
    prev = idx;
  }

  function flush() {
    if (!pending) return;
    const f = pending;
    out.byte(0x21); out.byte(0xF9); out.byte(4);
    out.byte((1 << 2) | (f.clear ? 1 : 0));     // disposal 1: keep what is there
    out.word(Math.min(65535, f.cs)); out.byte(f.clear ? clear : 0); out.byte(0);
    out.byte(0x2C); out.word(f.x); out.word(f.y); out.word(f.w); out.word(f.h); out.byte(0);
    lzw(f.data, Math.max(2, depth()));
    pending = null;
  }

  function lzw(data, min) {
    out.byte(min);
    const CLEAR = 1 << min, END = CLEAR + 1;
    let size = min + 1, next = END + 1, bits = 0, nbits = 0;
    const block = new Uint8Array(255);
    let len = 0;
    const push = b => {
      block[len++] = b;
      if (len === 255) { out.byte(255); for (let i = 0; i < 255; i++) out.byte(block[i]); len = 0; }
    };
    const emit = code => {
      bits |= code << nbits; nbits += size;
      while (nbits >= 8) { push(bits & 255); bits >>>= 8; nbits -= 8; }
    };
    const used = new Uint32Array(4096);
    let nused = 0;
    const wipe = () => { for (let i = 0; i < nused; i++) table[used[i]] = 0; nused = 0; };
    emit(CLEAR);
    let cur = data[0];
    for (let i = 1; i < data.length; i++) {
      const c = data[i];
      const key = (cur << 8) | c;
      const hit = table[key];
      if (hit) { cur = hit; continue; }
      emit(cur);
      if (next === 4096) {
        emit(CLEAR); wipe(); size = min + 1; next = END + 1;
      } else {
        if (next === (1 << size)) size++;
        table[key] = next++; used[nused++] = key;
      }
      cur = c;
    }
    wipe();
    emit(cur);
    emit(END);
    if (nbits > 0) push(bits & 255);
    if (len) { out.byte(len); for (let i = 0; i < len; i++) out.byte(block[i]); }
    out.byte(0);
  }

  function finish() {
    flush();
    out.byte(0x3B);
    images = [];
    return out.n;
  }

  function chunk(from, len) {
    const part = out.buf.subarray(from, Math.min(out.n, from + len));
    let s = '';
    for (let i = 0; i < part.length; i += 0x8000) s += String.fromCharCode.apply(null, part.subarray(i, i + 0x8000));
    return btoa(s);
  }

  return { start, add, palette, frame, finish, chunk };
})();
