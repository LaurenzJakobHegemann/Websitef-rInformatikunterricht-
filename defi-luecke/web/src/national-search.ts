// Search field for states, districts and independent cities (ARIA combobox with a list of hits).
import { kreise, laender } from './national-data';
import { $, h } from './national-format';
import { select } from './national-map';
import { makeRoom } from './national-sheet';
import type { Selection } from './national-state';

const MAX_HITS = 7;
const plain = (s: string) => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/ß/g, 'ss');

export function setupSearch(): void {
  const input = $<HTMLInputElement>('search');
  const list = $('search-list');
  const entries = [
    ...laender.features.map((f): Selection => ({ p: f.properties, level: 'land' })),
    ...kreise.features.map((f): Selection => ({ p: f.properties, level: 'kreis' })),
  ].map((s) => ({ s, key: plain(s.p.name), kind: s.level === 'land' ? 'Bundesland' : s.p.type }));
  let hits: typeof entries = [];
  let active = -1;

  const close = () => {
    list.hidden = true;
    input.setAttribute('aria-expanded', 'false');
    input.removeAttribute('aria-activedescendant');
    active = -1;
  };
  const mark = (i: number) => {
    active = i;
    [...list.children].forEach((li, k) => li.setAttribute('aria-selected', String(k === i)));
    input.setAttribute('aria-activedescendant', `hit-${i}`);
    list.children[i]?.scrollIntoView({ block: 'nearest' });
  };
  const choose = (i: number) => {
    const hit = hits[i];
    if (!hit) return;
    input.value = hit.s.p.name;
    close();
    input.blur(); // closes the keyboard on phones
    void select(hit.s);
  };
  const update = () => {
    const q = plain(input.value.trim());
    // beginning of the name, then beginning of a word, then anywhere
    const rank = (key: string) => (key.startsWith(q) ? 0 : key.split(/[\s-]/).some((w) => w.startsWith(q)) ? 1 : 2);
    hits = q ? entries.filter((e) => e.key.includes(q)).sort((a, b) => rank(a.key) - rank(b.key) || a.key.localeCompare(b.key)).slice(0, MAX_HITS) : [];
    list.replaceChildren(
      ...(hits.length
        ? hits.map((e, i) => {
            const li = h('li', { role: 'option', id: `hit-${i}`, 'aria-selected': 'false' }, h('span', null, e.s.p.name), h('small', null, e.kind));
            li.addEventListener('mousedown', (ev) => ev.preventDefault()); // keep the focus until the click
            li.addEventListener('click', () => choose(i));
            return li;
          })
        : [h('li', { class: 'none' }, 'Kein Kreis mit diesem Namen. Kleinere Orte findest du, wenn du in die Karte zoomst.')]),
    );
    if (!q) return close();
    list.hidden = false;
    input.setAttribute('aria-expanded', 'true');
    active = -1;
  };

  input.addEventListener('input', update);
  input.addEventListener('focus', () => {
    makeRoom(); // the keyboard of a phone covers the lower half
    input.parentElement!.scrollIntoView({ block: 'nearest' });
    input.select();
    if (input.value) update();
  });
  input.addEventListener('blur', close);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') close();
    else if (e.key === 'Enter') choose(Math.max(0, active));
    else if (e.key === 'ArrowDown' && hits.length) mark((active + 1) % hits.length);
    else if (e.key === 'ArrowUp' && hits.length) mark((active - 1 + hits.length) % hits.length);
    else return;
    e.preventDefault();
  });
}
