// Ayarlar: parmak sırası başparmak, işaret, orta, yüzük, serçe.
const SINGLES = ['10000', '01000', '00100', '00001']; // '00010' çıkarıldı
const PAIRS = ['11000', '10001', '01100', '01001']; // rahat yapılan ikililer
const LEVELS = [
  { steps: 4, pool: SINGLES, on: 800 },
  { steps: 5, pool: SINGLES, on: 650 },
  { steps: 5, pool: PAIRS, on: 650 },
  { steps: 6, pool: PAIRS, on: 500 },
];
const OFF = '00000', HOLD = 500, FIST = 200, GAP = 300, READY = 1500;
const NAMES = ['Başparmak', 'İşaret', 'Orta', 'Yüzük', 'Serçe'];
const nameOf = bits => NAMES.filter((_, i) => bits[i] === '1').join(' + ');

export function createGame(onText, onRunning) {
  let phase = 'idle', level = 0, queue = [], total = 0, t0 = 0;
  let armed = false, held = OFF, heldSince = 0;
  let lastStep = '';

  function newLevel(now) {
    const { steps, pool } = LEVELS[level];
    queue = Array.from({ length: steps }, () => pool[Math.floor(Math.random() * pool.length)]);
    total = steps; phase = 'ready'; t0 = now;
  }
  function end(message) {
  phase = 'idle'; onRunning(false); onText(message);
  document.dispatchEvent(new Event('game:end'));
  }

  // Her karede çağrılır; o anda LED'lerde görünmesi gereken değeri döndürür.
  function update(hand, now) {
    if (phase === 'idle') return hand;
    if (phase === 'ready') {
      onText(`Aşama ${level + 1}: hazır ol`);
      if (now - t0 >= READY) { phase = 'show'; t0 = now; }
      return OFF;
    }
    if (phase === 'show') {
      const period = LEVELS[level].on + GAP;
      const i = Math.floor((now - t0) / period);
      if (i < total) {
        const step = `${t0}:${i}`;
        if (step !== lastStep) {
          lastStep = step;
          document.dispatchEvent(new Event('game:show'));
        }
        onText(`Aşama ${level + 1}: izle (${i + 1}/${total})`);
        return (now - t0) % period < LEVELS[level].on ? queue[i] : OFF;
      }
      phase = 'input'; t0 = now; armed = false; held = OFF; heldSince = now;
      return OFF;
    }

    const left = Math.max(10, total * 2 + 2) * 1000 - (now - t0);
    if (left <= 0) { document.dispatchEvent(new Event('game:wrong')); end('Süre doldu, oyun bitti.'); return hand; }
    if (hand !== held) { held = hand; heldSince = now; }
    if (hand === OFF && now - heldSince >= FIST) armed = true;

    if (armed && hand !== OFF && now - heldSince >= HOLD) {
      if (hand !== queue[0]) {
        document.dispatchEvent(new Event('game:wrong'));
        end(`Yanlış: ${nameOf(queue[0])} olmalıydı. Oyun bitti.`);
        return hand;
      }
      queue.shift(); // FIFO: doğru adım listeden silinir
      document.dispatchEvent(new CustomEvent('game:correct', { detail: level }));
      armed = false;
      if (!queue.length) {
        level++;
        if (level === LEVELS.length) { end('Tebrikler, tüm aşamaları geçtin!'); return hand; }
        newLevel(now);
        return OFF;
      }
    }
    onText(`Aşama ${level + 1}: ${total - queue.length}/${total} doğru · ` +
      `${Math.ceil(left / 1000)} sn · ${armed ? 'işaretini yap' : 'yumruk yap'}`);
    return hand;
  }

  return {
    update,
    get running() { return phase !== 'idle'; },
    start() { level = 0; newLevel(performance.now()); onRunning(true); document.dispatchEvent(new Event('game:start')); },
    stop() { if (phase !== 'idle') end('Oyun durduruldu.'); },
  };
}