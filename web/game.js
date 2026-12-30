// Ayarlar: parmak sırası başparmak, işaret, orta, serçe.
const SINGLES = ['10000', '01000', '00100', '00001'];
const PAIRS = ['11000', '10001', '01100', '01001']; // rahat yapılan ikililer
const LEVELS = [
  { steps: 4, pool: SINGLES, on: 800 },
  { steps: 5, pool: SINGLES, on: 650 },
  { steps: 4, pool: PAIRS, on: 650 },
  { steps: 5, pool: PAIRS, on: 500 },
];
const OFF = '00000', HOLD = 500, FIST = 200, GAP = 300, READY = 1500, TURN = 500;
const NAMES = ['Başparmak', 'İşaret', 'Orta', 'Yüzük', 'Serçe'];
const nameOf = bits => NAMES.filter((_, i) => bits[i] === '1').join(' + ');
const emit = (name, detail) => document.dispatchEvent(new CustomEvent(`game:${name}`, { detail }));

// onText(aşama, büyük yazı, küçük yazı, tür)
export function createGame(onText, onRunning) {
  let phase = 'idle', level = 0, queue = [], total = 0, t0 = 0;
  let armed = false, held = OFF, heldSince = 0, lastStep = '';

  const stage = () => `Aşama ${Math.min(level + 1, LEVELS.length)}`;

  function newLevel(now) {
    const { steps, pool } = LEVELS[level];
    queue = Array.from({ length: steps }, () => pool[Math.floor(Math.random() * pool.length)]);
    total = steps; phase = 'ready'; t0 = now;
  }
  function end(title, detail = '', kind = 'over') {
    phase = 'idle'; onRunning(false); onText(stage(), title, detail, kind);
    emit('end');
  }

  // Her karede çağrılır; o anda LED'lerde görünmesi gereken değeri döndürür.
  function update(hand, now) {
    if (phase === 'idle') return hand;
    if (phase === 'ready') {
      onText(stage(), 'HAZIR OL');
      if (now - t0 >= READY) { phase = 'show'; t0 = now; }
      return OFF;
    }
    if (phase === 'show') {
      const period = LEVELS[level].on + GAP;
      const i = Math.floor((now - t0) / period);
      if (i < total) {
        const step = `${t0}:${i}`;
        if (step !== lastStep) { lastStep = step; emit('show'); }
        onText(stage(), 'İZLE');
        return (now - t0) % period < LEVELS[level].on ? queue[i] : OFF;
      }
      phase = 'input'; t0 = now; armed = false; held = OFF; heldSince = now;
      return OFF;
    }

    const left = Math.max(10, total * 2 + 2) * 1000 - (now - t0);
    if (left <= 0) { emit('wrong'); end('OYUN BİTTİ', 'Süre doldu'); return hand; }
    if (hand !== held) { held = hand; heldSince = now; }
    if (hand === OFF && now - heldSince >= FIST) armed = true;

    if (armed && hand !== OFF && now - heldSince >= HOLD) {
      if (hand !== queue[0]) {
        emit('wrong');
        end('OYUN BİTTİ', `${nameOf(queue[0])} olmalıydı`);
        return hand;
      }
      queue.shift(); // FIFO: doğru adım listeden silinir
      emit('correct', level);
      armed = false;
      if (!queue.length) {
        level++;
        if (level === LEVELS.length) { end('TEBRİKLER!', 'Tüm aşamaları geçtin', 'win'); return hand; }
        newLevel(now);
        return OFF;
      }
    }
    if (now - t0 < TURN) onText(stage(), 'SIRA SENDE');
    else onText(stage(), `${total - queue.length}/${total} · ${Math.ceil(left / 1000)} sn`,
      armed ? 'işaretini yap' : 'yumruk yap');
    return hand;
  }

  return {
    update,
    get running() { return phase !== 'idle'; },
    start() { level = 0; newLevel(performance.now()); onRunning(true); emit('start'); },
    stop() { if (phase !== 'idle') end('OYUN DURDURULDU', '', ''); },
  };
}