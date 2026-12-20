import {createConnection} from 'node:net';
import {Observer, labels, scenario} from './status.mjs';

// NDJSON split at byte boundaries. A partial frame may contain private text.
export function frames(input, limit, handle, abort) {
  let bytes = 0, parts = [], failed = false;
  function fail() { failed = true; parts = []; abort(); }
  input.on('data', buf => {
    if (failed) return;
    for (let start = 0; start < buf.length;) {
      const end = buf.indexOf(10, start);
      const piece = buf.subarray(start, end < 0 ? buf.length : end);
      bytes += piece.length;
      if (bytes > limit) return fail();
      parts.push(piece);
      if (parts.length >= 256) parts = [Buffer.concat(parts, bytes)];
      if (end < 0) break;
      const line = Buffer.concat(parts, bytes).toString('utf8').trim();
      parts = []; bytes = 0;
      if (line && handle(line) === false) return fail();
      start = end + 1;
    }
  });
}

export function subscribe(change, {
  path = process.env.MUSEGADGET_SOCKET || '/run/musegadget/musegadget.sock',
  warn = message => console.error('[Muse]', message), initialRetry = 1000,
  readyTimeout = 90000, detached = false
} = {}) {
  const observer = new Observer(change);
  let stopped = false, socket, retry, timeout, delay = initialRetry;
  const optional = t => detached ? t.unref() : t;
  const ticker = optional(setInterval(() => observer.tick(), 1000));
  function connect() {
    const s = socket = optional(createConnection({path}));
    let why = 'connection closed';
    timeout = optional(setTimeout(() => { why = 'ready timeout'; s.destroy(); }, readyTimeout));
    s.once('connect', () => s.write('{"op":"subscribe_chat"}\n'));
    s.on('error', error => {
      why = ['ENOENT','EACCES','ECONNREFUSED','ECONNRESET'].includes(error.code) ? error.code : 'socket error';
    });
    frames(s, 2097152, line => {
      if (stopped) return false;
      let r;
      try { r = JSON.parse(line); } catch { return false; }
      if (!observer.record(r)) return false;
      if (r.type === 'ready') { clearTimeout(timeout); delay = initialRetry; }
      return true;
    }, () => { why = 'invalid record or subscription refused'; s.destroy(); });
    s.once('close', () => {
      clearTimeout(timeout);
      observer.disconnect();
      if (stopped) return;
      warn(why + ', retry in ' + delay / 1000 + ' s');
      retry = optional(setTimeout(connect, delay));
      delay = Math.min(delay * 2, 30000);
    });
  }
  connect();
  return () => {
    stopped = true;
    clearInterval(ticker); clearTimeout(timeout); clearTimeout(retry);
    socket.destroy(); observer.disconnect();
  };
}

export function simulate(change, interval = 3200) {
  const observer = new Observer(change);
  let i = 0;
  const step = () => observer.record(scenario[i++ % scenario.length]);
  step();
  const timer = setInterval(step, interval);
  return () => clearInterval(timer);
}

// Optional Linux -> Windows SSH pipeline. Only fixed ASCII labels, never SDK frames.
export function receive(input, change, ttl = 15000) {
  let deadline, active = true;
  const offline = () => change('Offline');
  function stop() {
    if (!active) return;
    active = false; clearTimeout(deadline); offline(); input.pause();
  }
  input.once('end', stop); input.once('error', stop); input.once('close', stop);
  frames(input, 80, line => {
    if (!active || !line.startsWith('MUSE1 ') || !labels.has(line.slice(6))) return false;
    clearTimeout(deadline);
    deadline = setTimeout(offline, ttl).unref();
    change(line.slice(6));
  }, () => { console.error('[Muse] Unexpected stream. Restart the SSH pipeline.'); stop(); });
  return stop;
}

