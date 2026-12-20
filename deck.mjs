import {readFile} from 'node:fs/promises';
import {resolve, join} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {withMuse} from './status.mjs';

export async function loadBridge() {
  const root = resolve(process.env.AGENTDECK_BRIDGE ||
    fileURLToPath(new URL('../AgentDeck/bridge/', import.meta.url)));
  const pkg = JSON.parse(await readFile(join(root,'package.json'),'utf8'));
  if (pkg.name !== '@agentdeck/bridge' || pkg.version !== '2.4.1') {
    throw Error('Expected @agentdeck/bridge 2.4.1. See README.md.');
  }
  const file = name => pathToFileURL(join(root,'dist',name + '.js')).href;
  const {BridgeCore} = await import(file('bridge-core'));
  for (const key of ['setSessionsEnricher','buildSessionsSnapshot','maybeBroadcastSessionsList']) {
    if (typeof BridgeCore?.prototype?.[key] !== 'function') throw Error('Missing BridgeCore.' + key);
  }
  return {BridgeCore, file};
}

// Intercept the daemon registration only once. Keep all native enrichers,
// ordering and activity calculations intact. No files on disk are patched.
export function attach(BridgeCore, startSource) {
  const proto = BridgeCore.prototype;
  const register = proto.setSessionsEnricher;
  let started = false;
  proto.setSessionsEnricher = function(...args) {
    const result = register.apply(this, args);
    proto.setSessionsEnricher = register;
    const core = this, build = core.buildSessionsSnapshot;
    let current = 'Offline';
    core.buildSessionsSnapshot = async function(...params) {
      return withMuse(await build.apply(this, params), current);
    };
    started = true;
    startSource(label => {
      if (current === label) return;
      current = label;
      core.maybeBroadcastSessionsList();
    });
    return result;
  };
  return () => started;
}

export async function runDeck(startSource, lan) {
  const {BridgeCore,file} = await loadBridge();
  const {runCli} = await import(file('cli'));
  if (typeof runCli !== 'function') throw Error('Missing runCli');
  const attached = attach(BridgeCore, startSource);
  setTimeout(() => {
    if (!attached()) console.error('[Muse] No daemon registration seen. Check for a running AgentDeck daemon.');
  }, 20000).unref();
  await runCli([process.execPath, fileURLToPath(file('cli')), 'daemon','start','--foreground',
    '--no-build','--no-upgrade', ...(lan ? [] : ['--loopback'])]);
}

export async function verify() {
  const {file} = await loadBridge();
  const {prepareForSerial} = await import(file('esp32-serial'));
  const {runCli} = await import(file('cli'));
  if (typeof runCli !== 'function') throw Error('Missing runCli');
  for (const label of ['Online','Thinking','Replying','Failed']) {
    const out = prepareForSerial({type:'sessions_list',sessions:withMuse([],label)}, {deviceInfo:{board:'ips_35'}});
    const row = out.sessions[0];
    if (row?.agentType !== 'muse' || row.projectName !== 'Muse ' + label || !row.alive ||
      row.controllerInput === true || row.controllerAnswerable === true) throw Error('Unexpected board projection');
    console.log(JSON.stringify(out));
  }
  console.log('OK: AgentDeck 2.4.1 exports + IPS35 serial projection (no USB access)');
}

