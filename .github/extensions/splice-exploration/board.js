const board = document.querySelector('#board');
const design = document.querySelector('#design');
const back = document.querySelector('#back');
const latest = document.querySelector('#latest');
const status = document.querySelector('#status');
let current;
let reading;
let returnPoint;
let pending;
let connected = false;

function position(article) {
  const top = article.getBoundingClientRect().top;
  const item = [...article.querySelectorAll('[data-key]')].find(node =>
    node.getClientRects().length && node.getBoundingClientRect().bottom > top);
  return { key: item?.dataset.key, offset: item?.getBoundingClientRect().top - top, scroll: article.scrollTop };
}

function restore(article, point) {
  if (!point) return;
  const item = [...article.querySelectorAll('[data-key]')].find(node => node.dataset.key === point.key);
  if (item) {
    article.scrollTop += item.getBoundingClientRect().top - article.getBoundingClientRect().top - point.offset;
  } else {
    article.scrollTop = point.scroll;
  }
}

function showDesign(name, refresh = false) {
  if (!Object.hasOwn(current.designs, name)) return;
  const point = refresh ? position(design) : null;
  if (!reading) returnPoint = position(board);
  reading = { name, text: current.designs[name] };
  board.hidden = latest.hidden = true;
  back.hidden = design.hidden = false;
  render(design, reading.text);
  design.scrollTop = 0;
  restore(design, point);
  back.focus();
  status.textContent = 'Design snapshot';
}

back.onclick = () => {
  reading = undefined;
  back.hidden = latest.hidden = design.hidden = true;
  board.hidden = false;
  restore(board, returnPoint);
  status.textContent = connected ? 'Live board' : 'Snapshot only. Live files unavailable.';
};
latest.onclick = () => showDesign(reading.name, true);

function inline(node, text, article) {
  let start = 0;
  for (const match of text.matchAll(/\[([^\]]+)\]\(([^)]+)\)/g)) {
    const [, label, target] = match;
    const [name, fragment] = target.replace(/^\.\//, '').split('#', 2);
    const link = document.createElement('button');
    if (article === board && Object.hasOwn(current.designs, name)) {
      link.onclick = () => {
        showDesign(name);
        if (fragment) {
          const section = [...design.querySelectorAll('[data-anchor]')].find(n =>
            n.dataset.anchor === decodeURIComponent(fragment));
          if (section) section.scrollIntoView();
          else status.textContent = 'Design section unavailable. Check the Markdown link.';
        }
      };
    } else if (article === design && /^(?:\.\/)?thinking\.md(?:#.*)?$/.test(target)) {
      link.onclick = () => back.click();
    } else if (target.startsWith('#')) {
      link.onclick = () => {
        const heading = [...article.querySelectorAll('[data-anchor]')].find(n => n.dataset.anchor === target.slice(1));
        if (heading) {
          const detail = heading.closest('details');
          if (detail) detail.open = true;
          heading.scrollIntoView();
        }
      };
    } else {
      continue;
    }
    link.textContent = label;
    node.append(text.slice(start, match.index), link);
    start = match.index + match[0].length;
  }
  node.append(text.slice(start));
}

function render(article, text) {
  const expanded = new Set([...article.querySelectorAll('details[open]')].map(node => node.dataset.question));
  article.replaceChildren();
  let section = '';
  const anchors = new Map();
  let parent = article;
  let paragraph;
  for (const line of text.split(/\r?\n/)) {
    const heading = /^(#{1,6}) (.+)/.exec(line);
    if (!line.trim()) {
      paragraph = null;
      continue;
    }
    if (!heading) {
      if (!paragraph) {
        paragraph = document.createElement('p');
        paragraph.dataset.key = `${section}:${line}`;
        parent.append(paragraph);
      } else paragraph.append('\n');
      inline(paragraph, line, article);
      continue;
    }
    paragraph = null;
    const depth = heading[1].length;
    const title = heading[2];
    if (depth <= 2) {
      section = title;
      parent = article;
    }
    const question = article === board && section === 'Open questions' && depth === 3;
    if (question) {
      parent = document.createElement('details');
      parent.dataset.question = title.replace(/\s*In focus\s*/i, '').trim();
      parent.open = expanded.has(parent.dataset.question);
      article.append(parent);
    }
    const node = document.createElement(question ? 'summary' : `h${depth}`);
    node.dataset.key = `${section}:${question ? parent.dataset.question : title}`;
    const anchor = title.toLowerCase().replace(/[^\p{L}\p{N} _-]/gu, '').replaceAll(' ', '-');
    const occurrence = anchors.get(anchor) ?? 0;
    anchors.set(anchor, occurrence + 1);
    node.dataset.anchor = occurrence ? `${anchor}-${occurrence}` : anchor;
    node.textContent = title;
    parent.append(node);
  }
}

async function refresh() {
  pending?.abort();
  const request = new AbortController();
  pending = request;
  try {
    const response = await fetch('/snapshot', { headers: {'X-Splice-Board': '1'}, signal: request.signal });
    if (!response.ok) throw new Error('Board unavailable');
    const next = await response.json();
    if (pending !== request) return;
    connected = true;
    const changed = current?.board !== next.board;
    current = next;
    if (changed) {
      const point = board.hidden ? null : position(board);
      render(board, current.board);
      restore(board, point);
    }
    const removed = reading && !Object.hasOwn(current.designs, reading.name);
    latest.hidden = !reading || removed || reading.text === current.designs[reading.name];
    status.textContent = removed ? 'Snapshot only: design no longer linked.' : reading ? 'Design snapshot' : 'Live board';
  } catch (error) {
    if (error.name !== 'AbortError') unavailable();
  }
}

function unavailable() {
  connected = false;
  pending?.abort();
  latest.hidden = true;
  status.textContent = 'Live files unavailable. Any visible text is a snapshot. Continue in chat and Markdown.';
}

const changes = new EventSource('/changes');
changes.onmessage = refresh;
changes.onerror = unavailable;
