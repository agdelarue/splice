import { CanvasError, createCanvas, joinSession } from '@github/copilot-sdk/extension';
import { constants, watch } from 'node:fs';
import { open as openFile, readFile, realpath } from 'node:fs/promises';
import { createServer } from 'node:http';
import { once } from 'node:events';
import { basename, join, posix } from 'node:path';
import declaration from './extension.json' with { type: 'json' };

const [canvas] = declaration.canvases;
const topicName = new RegExp(canvas.inputSchema.properties.topic.pattern);
const panels = new Map();
const root = await realpath(new URL('../../../', import.meta.url));
const assets = new Map([
  ['/', ['board.html', 'text/html']],
  ['/board.js', ['board.js', 'text/javascript']],
  ['/board.css', ['board.css', 'text/css']],
]);

async function markdown(folder, name) {
  const path = join(folder, name);
  if (await realpath(path) !== path) {
    throw new CanvasError('invalid_path', 'Only regular Markdown files in this topic can be displayed.');
  }
  const file = await openFile(path, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK);
  try {
    if (!(await file.stat()).isFile()) throw new CanvasError('invalid_path', 'Expected a regular file.');
    return new TextDecoder('utf-8', { fatal: true }).decode(await file.readFile());
  } finally {
    await file.close();
  }
}

function designName(href, topic) {
  if (/^https:\/\//i.test(href)) return;
  const path = decodeURIComponent(href.split(/[?#]/, 1)[0]);
  if (!path || /^(?:\.\/)?thinking\.md$/.test(path)) return;
  // Trial citations may point outside boards/, but are never opened by the provider.
  const target = posix.resolve('/boards', topic, path);
  if (!path.startsWith('/') && target.startsWith(`/spikes/${topic}/`)) return;
  const name = path.replace(/^\.\//, '');
  if (!/^design-[a-z][a-z0-9]*(?:-[a-z0-9]+)*\.md$/.test(name)) {
    throw new CanvasError('invalid_design', 'Cannot display a design outside this topic. Use chat and Markdown.');
  }
  return name;
}

async function snapshot(folder) {
  const raw = await markdown(folder, 'thinking.md');
  const definitions = new Map([...raw.matchAll(/^ {0,3}\[([^\]\n]+)\]:[ \t]+(\S+)/gm)]
    .map(([, label, target]) => [label.toLowerCase(), target.replace(/^<|>$/g, '')]));
  const board = raw.replace(/\[([^\]\n]+)\]\[([^\]\n]*)\]/g, (_, label, ref) => {
    const href = definitions.get((ref || label).toLowerCase());
    if (!href) throw new CanvasError('missing_link', 'Missing Markdown reference definition.');
    return `[${label}](${href})`;
  });
  const designs = {};
  const section = board.split(/^## Designs\s*$/m)[1]?.split(/^## /m)[0] ?? '';
  for (const [, href] of section.matchAll(/\[[^\]\n]+\]\(([^)]+)\)/g)) {
    const name = designName(href, basename(folder));
    if (name) designs[name] ??= await markdown(folder, name);
  }
  return { board, designs };
}

async function open({ instanceId, input, workingDirectory, session }) {
  if (typeof input?.topic !== 'string' || !topicName.test(input.topic)) {
    throw new CanvasError('invalid_topic', 'Choose a single lowercase topic name.');
  }
  const folder = join(root, 'explorations', 'boards', input.topic);
  const key = JSON.stringify([session.sessionId, instanceId]);
  const previous = panels.get(key);
  try {
    if (!workingDirectory || await realpath(workingDirectory) !== root) {
      throw new CanvasError('wrong_workspace', 'Cannot verify the working copy for this chat.');
    }
    if (previous && previous.folder !== folder) {
      throw new CanvasError('wrong_topic', 'Open a separate panel for another topic.');
    }
    const { board } = await snapshot(folder);
    const title = board.match(/^# (.+)$/m)?.[1] ?? input.topic;
    if (previous) return { url: previous.url, title };
    const server = createServer(async (req, res) => {
      res.setHeader('Cache-Control', 'no-store');
      res.setHeader('Content-Security-Policy', "default-src 'self'; object-src 'none'; base-uri 'none'");
      res.setHeader('Cross-Origin-Resource-Policy', 'same-origin');
      res.setHeader('X-Content-Type-Options', 'nosniff');
      if (req.method !== 'GET' || req.headers.host !== `127.0.0.1:${server.address().port}` ||
          req.headers['sec-fetch-site'] === 'cross-site' && req.url !== '/') {
        res.writeHead(403).end();
        return;
      }
      try {
        if (req.url === '/changes' && req.headers.accept === 'text/event-stream') {
          const watcher = watch(folder, () => res.write('data: changed\n\n'));
          res.on('close', () => watcher.close());
          watcher.on('error', error => {
            session.log(`Exploration watch failed: ${error.code}`);
            res.end();
          });
          res.writeHead(200, {'Content-Type': 'text/event-stream'});
          res.write('data: connected\n\n');
        } else if (req.url === '/snapshot' && req.headers['x-splice-board'] === '1') {
          const data = await snapshot(folder);
          res.writeHead(200, {'Content-Type': 'application/json'}).end(JSON.stringify(data));
        } else if (assets.has(req.url)) {
          const [name, type] = assets.get(req.url);
          const bytes = await readFile(new URL(name, import.meta.url));
          res.writeHead(200, {'Content-Type': `${type}; charset=utf-8`}).end(bytes);
        } else {
          res.writeHead(404).end();
        }
      } catch (error) {
        session.log(`Exploration read failed: ${error.code}`);
        res.writeHead(503).end('Cannot read this board or a linked design. Use chat and Markdown.');
      }
    });
    server.listen(0, '127.0.0.1');
    await once(server, 'listening');
    const url = `http://127.0.0.1:${server.address().port}/`;
    panels.set(key, { server, folder, url });
    return { url, title };
  } catch (error) {
    throw new CanvasError('board_unavailable', `Cannot open this board (${error.code}). Continue in chat and Markdown.`);
  }
}

await joinSession({
  canvases: [createCanvas({
    ...canvas,
    open,
    onClose({ instanceId, session }) {
      const key = JSON.stringify([session.sessionId, instanceId]);
      const panel = panels.get(key);
      panel?.server.close();
      panel?.server.closeAllConnections();
      panels.delete(key);
    },
  })],
});
