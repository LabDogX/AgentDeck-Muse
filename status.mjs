// Meta Muse main chat -> coarse, allow-listed AgentDeck states.
// No prompts, reply text, tool arguments or event IDs enter the projection.
const active = new Map([
  ['thinking','Thinking'], ['planning','Planning'], ['researching','Research'],
  ['working','Working'], ['executing','Working'], ['processing','Working'],
  ['generating','Replying'], ['responding','Replying'],
  ['listening','Listening'], ['speaking','Speaking']
]);
const terminal = new Map([
  ['completed','Done'], ['failed','Failed'], ['errored','Failed'],
  ['cancelled','Canceled'], ['canceled','Canceled']
]);
const busy = new Set(active.values());
export const labels = new Set(['Offline','Online','Idle','Unknown','Replied', ...busy, ...terminal.values()]);
export const SESSION = 'observed:muse:main';
export function withMuse(rows, label) {
  if (!labels.has(label) || label === 'Offline' || rows.some(r => r.id === SESSION)) return rows;
  const projectName = 'Muse ' + label;
  return [...rows, {
    id: SESSION, agentType: 'muse', port: 0, alive: true, projectName,
    displayName: projectName, modelName: 'Meta Muse',
    state: busy.has(label) ? 'processing' : label === 'Failed' ? 'error' : 'idle',
    controlMode: 'observed', controllerInput: false, liveAnswerable: false,
    activity: label
  }];
}
export const STALE = 15 * 60 * 1000, HOLD = 12000;
function valid(id) { return typeof id === 'string' && id.length > 0 && id.length <= 512; }
function remember(collection, id) {
  collection.add(id);
  if (collection.size > 256) collection.delete(collection.values().next().value);
}
const deltas = new Set(['delta.message_start','delta.text_append','delta.message_done']);
const isObject = v => v !== null && typeof v === 'object' && !Array.isArray(v);

export class Observer {
  constructor(onChange, clock = () => performance.now()) {
    this.onChange = onChange;
    this.clock = clock;
    this.label = 'Offline';
    this.reset();
  }
  reset() {
    this.users = new Set();
    this.finished = new Set();
    this.closedTasks = new Set();
    this.tasks = new Set();
    this.replies = new Set();
    this.seq = new Map();
    this.outcome = null;
    this.last = this.clock();
  }
  set(label) {
    this.last = this.clock();
    if (this.label === label) return;
    this.label = label;
    this.onChange(label);
  }
  disconnect() { this.reset(); this.set('Offline'); }
  tick() {
    const age = this.clock() - this.last;
    if (busy.has(this.label) && age >= STALE) {
      this.tasks.clear(); this.replies.clear(); this.outcome = null;
      this.set('Unknown');
    } else if (this.outcome && age >= HOLD && !this.tasks.size && !this.replies.size) {
      this.outcome = null;
      this.set('Idle');
    }
  }
  finish() {
    if (this.replies.size) this.set('Replying');
    else if (this.tasks.size) this.set('Working');
    else this.set(this.outcome || 'Idle');
  }
  // false asks the transport to reconnect. Ignore unknown future events.
  record(r) {
    if (!isObject(r) || r.type === 'error') return false;
    if (r.type === 'ready') {
      this.reset(); this.set('Online'); return true;
    }
    if (this.label === 'Offline') return false;
    if (r.type === 'chat_event') this.feed(r.event);
    return true;
  }
  feed(e) {
    if (!isObject(e) || e.type !== 'event' || !isObject(e.payload)) return;
    const p = e.payload, name = e.event;
    if (name === 'task.status') {
      const key = p.task_id ?? null;
      if (key !== null && !valid(key)) return;
      if (key && this.closedTasks.has(key)) return;
      if (p.status === 'running') {
        if (!this.tasks.size) this.outcome = null;
        remember(this.tasks, key);
        this.finish();
      } else if (terminal.has(p.status)) {
        // A historical completion must not clear a different current task.
        if (key && this.tasks.size && !this.tasks.has(key) && !this.tasks.has(null)) return;
        if (key) remember(this.closedTasks, key);
        if (key && !this.tasks.has(key)) this.tasks.delete(null);
        this.tasks.delete(key);
        const result = terminal.get(p.status);
        if (this.outcome !== 'Failed' && (this.outcome !== 'Canceled' || result === 'Failed')) this.outcome = result;
        this.finish();
      }
      return;
    }
    if (name === 'agent.status') {
      const code = p.activity_code ?? p.status;
      if (code === 'idle' || code === 'online') {
        if (!this.tasks.size && !this.replies.size && !this.outcome) this.set('Idle');
      } else if (active.has(code)) {
        if (!this.tasks.size && !this.replies.size) this.outcome = null;
        this.set(this.replies.size ? 'Replying' : active.get(code));
      }
      return;
    }
    const user = name === 'message.user';
    if (!user && name !== 'message.assistant' && !deltas.has(name)) return;
    if (p.role != null && p.role !== (user ? 'user' : 'assistant')) return;
    let id = p.message_id || e.message_id || p.id;
    if (!valid(id)) return;
    if (!user) id = id.replace(/^assistant-msg-/, '');
    if (!id || (user && p.display_text_ready === false)) return;
    // Message rows and deltas use independent sequence counters.
    const stream = deltas.has(name) ? 'delta' : name;
    if (Number.isSafeInteger(e.seq)) {
      if (e.seq <= (this.seq.get(stream) ?? -Infinity)) return;
      this.seq.set(stream, e.seq);
    }
    if (user) {
      if (this.users.has(id)) return;
      remember(this.users, id);
      if (!this.tasks.size) this.outcome = null;
      this.set('Thinking');
    } else if (!this.finished.has(id)) {
      if (name === 'delta.message_done' || (name === 'message.assistant' && p.display_text_ready !== false)) {
        remember(this.finished, id);
        this.replies.delete(id);
        if (!this.tasks.size) this.outcome ??= 'Replied';
        this.finish();
      } else {
        remember(this.replies, id);
        this.set('Replying');
      }
    }
  }
}

export function chat(event, payload, seq) {
  return { type:'chat_event', event:{ type:'event', event, payload, seq } };
}
export const scenario = [
  {type:'ready'}, chat('message.user',{id:'u1'}),
  chat('agent.status',{activity_code:'researching'}),
  chat('task.status',{task_id:'t1',status:'running'}),
  chat('delta.message_start',{message_id:'r1'}),
  chat('delta.message_done',{message_id:'r1'}),
  chat('task.status',{task_id:'t1',status:'completed'}),
  chat('message.user',{id:'u2'}), chat('task.status',{task_id:'t2',status:'running'}),
  chat('task.status',{task_id:'t2',status:'failed'})
];

