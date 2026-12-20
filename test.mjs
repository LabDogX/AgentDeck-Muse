import test from 'node:test';
import assert from 'node:assert/strict';
import {once} from 'node:events';
import {PassThrough} from 'node:stream';
import {createServer} from 'node:net';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {setTimeout as sleep} from 'node:timers/promises';
import {Observer, chat, withMuse, HOLD, STALE, scenario} from './status.mjs';
import {subscribe, frames, receive} from './transport.mjs';
import {attach} from './deck.mjs';
import {labels} from './status.mjs';
import {readFileSync} from 'node:fs';

test('USB catalog matches all current states', () => {
  const catalog = JSON.parse(readFileSync(new URL('ips35.json',import.meta.url),'utf8'));
  assert.deepEqual(new Set(Object.keys(catalog)),labels);
  for (const label of labels) {
    const native = withMuse([],label);
    const rows = catalog[label].sessions;
    assert.equal(rows.length,native.length);
    for (const [index,row] of rows.entries()) {
      for(const key of ['id','projectName','state','agentType','activity','controllerInput','alive'])
        assert.equal(row[key],native[index][key]);
    }
  }
});

function setup() {
  let now = 0;
  const log = [], obs = new Observer(label => log.push(label), () => now);
  obs.record({type:'ready'});
  return {obs,log,send:(...args) => obs.record(chat(...args)),advance:dt => {now+=dt; obs.tick();}};
}

test('demo distinguishes a finished message from a finished task', () => {
  const {obs,log,advance} = setup();
  scenario.slice(1).forEach(r => obs.record(r));
  advance(HOLD);
  assert.deepEqual(log,['Online','Thinking','Research','Working','Replying','Working','Done','Thinking','Working','Failed','Idle']);
});
test('independent sequences, prefix aliases, replay and unfinished assistant rows', () => {
  const {send,obs,log} = setup();
  send('message.user',{message_id:'a'},50);
  send('delta.message_start',{message_id:'r'},4);
  send('message.user',{id:'a'},51);
  send('message.assistant',{message_id:'assistant-msg-r',display_text_ready:false},1);
  assert.equal(obs.label,'Replying');
  send('delta.message_done',{message_id:'r'},5);
  send('message.assistant',{message_id:'assistant-msg-r'},2);
  send('delta.text_append',{message_id:'old'},3);
  assert.deepEqual(log,['Online','Thinking','Replying','Replied']);
});
test('concurrent tasks retain errors and ignore duplicate closed tasks', () => {
  const {send,obs} = setup();
  const task = (task_id,status) => send('task.status',{task_id,status});
  task('a','running'); task('b','running'); task('a','errored');
  send('agent.status',{activity_code:'idle'});
  assert.equal(obs.label,'Working');
  task('b','completed'); task('a','running');
  assert.equal(obs.label,'Failed');
  task('c','running'); task('c','cancelled');
  assert.equal(obs.label,'Canceled');
});
test('quiet timeout is unknown, socket loss removes the row, ready resets', () => {
  const {send,obs,advance} = setup();
  send('message.user',{id:'a'}); advance(STALE);
  assert.equal(obs.label,'Unknown');
  obs.disconnect(); assert.deepEqual(withMuse([],obs.label),[]);
  assert.equal(obs.record(chat('message.user',{id:'a'})),false);
  obs.record({type:'ready'}); send('message.user',{id:'a'}); assert.equal(obs.label,'Thinking');
});
test('private payload fields, malformed events and arbitrary labels stay out', () => {
  const {obs,send,log} = setup();
  for (const x of [null,{},[],{event:'message.user',payload:{id:'private'}}]) obs.record({type:'chat_event',event:x});
  send('agent.status',{activity_code:'private'}); send('message.user',{id:'private',role:'tool'});
  assert.deepEqual(log,['Online']);
  send('message.user',{id:'private',text:'private',session_id:'private'});
  const [row] = withMuse([],obs.label);
  assert.equal(row.projectName,'Muse Thinking'); assert.equal(row.controllerInput,false);
  assert.equal(row.liveAnswerable,false); assert.equal(row.controlMode,'observed');
  assert.ok(!JSON.stringify(row).includes('private'));
  assert.deepEqual(withMuse([],'private'),[]);
  assert.equal(obs.record({type:'error',error:'private'}),false);
});
test('daemon adapter preserves native rows and callbacks, with no duplicate', async () => {
  const native = {id:'codex',state:'processing'};
  class Core {
    setSessionsEnricher(fn) { this.enrich=fn; }
    async buildSessionsSnapshot() {return this.enrich([native]);}
    maybeBroadcastSessionsList(){this.calls=(this.calls||0)+1;}
  }
  let update;
  const original = Core.prototype.setSessionsEnricher;
  const attached = attach(Core,send=>{update=send;});
  const c = new Core();
  c.setSessionsEnricher(rows=>[...rows,{id:'hermes'}]);
  assert.ok(attached()); assert.equal(Core.prototype.setSessionsEnricher,original);
  update('Thinking'); update('Thinking'); assert.equal(c.calls,1);
  const rows = await c.buildSessionsSnapshot();
  assert.equal(rows[0],native); assert.equal(rows[1].id,'hermes');
  assert.equal(rows[2].state,'processing'); assert.equal(withMuse(rows,'Online').length,3);
  update('Offline'); assert.equal((await c.buildSessionsSnapshot()).length,2);
});
test('NDJSON supports split UTF-8, coalesced records and size cutoff', () => {
  const stream=new PassThrough(), log=[];
  frames(stream,6,s=>log.push(s),()=>log.push('abort'));
  const data=Buffer.from('你好\nok\n1234567\nmore\n');
  stream.write(data.subarray(0,1)); stream.end(data.subarray(1));
  assert.deepEqual(log,['你好','ok','abort']);
});
test('status-only relay expires and clears on EOF', async () => {
  const log=[], s=new PassThrough();
  receive(s,x=>log.push(x),20);
  s.write('MUSE1 Working\r\n'); await sleep(50); s.end('MUSE1 Replying\n');
  await once(s,'end');
  assert.deepEqual(log,['Working','Offline','Replying','Offline']);
});
test('local SDK emulator verifies the exact request, redaction and reconnect', {timeout:5000}, async t => {
  const path=process.platform==='win32' ? '\\\\.\\pipe\\muse-'+process.pid : join(tmpdir(),'muse-'+process.pid+'.sock');
  const requests=[], log=[], warns=[], clients=new Set();
  const server=createServer(client=>{
    clients.add(client); client.on('close',()=>clients.delete(client)); client.on('error',()=>{});
    let req='';
    client.on('data',b=>{
      req+=b; if (!req.includes('\n')) return;
      requests.push(req);
      const event=requests.length===1 ? chat('message.user',{id:'secret',text:'secret'}) : chat('agent.status',{activity_code:'planning'});
      client.write('{"type":"rea');
      client.write('dy"}\n'+JSON.stringify(event)+'\n');
      if (requests.length===1) client.end('{"type":"error","error":"secret"}\n');
    });
  });
  server.listen(path); await once(server,'listening');
  const stop=subscribe(s=>log.push(s),{path,initialRetry:10,warn:s=>warns.push(s)});
  t.after(()=>{stop(); for (const c of clients) c.destroy(); server.close();});
  for(let i=0;i<100 && !log.includes('Planning');i++) await sleep(15);
  assert.deepEqual(requests,['{"op":"subscribe_chat"}\n','{"op":"subscribe_chat"}\n']);
  assert.deepEqual(log,['Online','Thinking','Offline','Online','Planning']);
  assert.ok(!JSON.stringify(warns).includes('secret'));
});

