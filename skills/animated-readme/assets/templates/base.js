/* Helpers of the 1600 px templates (BASE_JS slot). `page` builds once, after the fonts are loaded. */
const $ = id => document.getElementById(id);
const esc = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
// `**word**` marks a word of a title.
const rich = t => esc(t).replace(/\*\*(.+?)\*\*/g, '<mark>$1</mark>');
const make = (parent, cls, html, tag) => {
  const e = document.createElement(tag || 'div');
  if (cls) e.className = cls;
  if (html !== undefined) e.innerHTML = html;
  parent.appendChild(e);
  return e;
};
const anim = (el, frames, dur, delay, easing) => el.animate(frames,
  { duration: dur * 1000, delay: delay * 1000, fill: 'both', easing: easing || 'cubic-bezier(.2,.8,.2,1)' });
const appear = (el, delay, dur) => anim(el, [{ opacity: 0, transform: 'translateY(14px)' }, { opacity: 1, transform: 'none' }], dur || 0.45, delay);
// Make text smaller until it fits its box (styles bring wider fonts), never under `min` px.
const fit = (el, min, tall) => {
  let px = parseFloat(getComputedStyle(el).fontSize);
  while (px > min && (el.scrollWidth > el.clientWidth + 1 || (tall && el.scrollHeight > el.clientHeight + 1))) el.style.fontSize = --px + 'px';
};
function page(build, frame) {
  if (D.theme) for (const [k, v] of Object.entries(D.theme)) document.documentElement.style.setProperty('--' + k, v);
  let built = false;
  window.__seek = ms => {
    if (!built) {
      built = true;
      const h = $('title');
      if (h) { h.innerHTML = rich(D.title || ''); h.style.width = '100%'; fit(h, 32); }
      build();
      const c = $('cover');
      if (c) anim(c, [{ opacity: 0 }, { opacity: 1 }], 0.5, D._dur - 0.6, 'linear');
    }
    return frame ? frame(ms / 1000) : 0;
  };
}
