import {Observer, scenario, withMuse} from './status.mjs';
import {subscribe, simulate, receive} from './transport.mjs';
import {runDeck, verify} from './deck.mjs';

async function main([mode, ...args]) {
  const isDeck = ['deck','deck-demo','deck-stdin'].includes(mode);
  if (!['demo','watch','stream','verify'].includes(mode) && !isDeck ||
     (args.length && (!isDeck || args.length !== 1 || args[0] !== '--lan'))) {
    console.error('node muse.mjs demo | watch | stream | verify | deck[-demo|-stdin] [--lan]');
    process.exitCode = 2; return;
  }
  if (['watch','stream','deck'].includes(mode) && process.platform !== 'linux' && !process.env.MUSEGADGET_SOCKET) {
    throw Error('Real Muse requires a paired Linux service. See README.md for deck-stdin and SSH.');
  }
  if (mode === 'demo') {
    console.error('[Muse] SIMULATION / local only');
    const observer = new Observer(label => console.log(JSON.stringify({type:'sessions_list', sessions:withMuse([], label)})));
    for (const record of scenario) observer.record(record);
    observer.disconnect();
  } else if (mode === 'watch') {
    console.error('[Muse] Waiting for local subscription...');
    subscribe(label => console.log('Muse ' + label));
  } else if (mode === 'stream') {
    let current = 'Offline';
    const send = () => { if (!process.stdout.writableNeedDrain) process.stdout.write('MUSE1 ' + current + '\n'); };
    process.stdout.on('error', () => process.exit(1));
    subscribe(label => { current = label; send(); });
    send(); setInterval(send, 3000);
  } else if (mode === 'verify') {
    await verify();
  } else {
    await runDeck(update => {
      console.error('[Muse] Attached / ' + mode + (args.length ? ' / AgentDeck LAN' : ' / loopback + USB'));
      let previous;
      function change(label) {
        if (label === previous) return;
        previous = label;
        console.error('[Muse] ' + label);
        update(label);
      }
      if (mode === 'deck-demo') simulate(change);
      else if (mode === 'deck-stdin') receive(process.stdin, change);
      else subscribe(change, {detached:true});
    }, args.includes('--lan'));
  }
}
main(process.argv.slice(2)).catch(e => {
  console.error('[Muse]',e.message);
  if (e.code === 'ENOENT' || e.code === 'ERR_MODULE_NOT_FOUND')
    console.error('Check AGENTDECK_BRIDGE and the AgentDeck build. See README.md.');
  process.exitCode = 1;
});

