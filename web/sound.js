// Oyun sesleri: ses dosyası gerekmez, Web Audio ile üretilir.
// from/to: frekans (Hz), length: süre (sn), volume: 0-1, hold: sesin sabit kaldığı süre (sn)
const SOUNDS = {
  show:    { wave: 'triangle', from: 220, to: 170, length: 0.18, volume: 0.3 },  // tok "bup"
  correct: { wave: 'triangle', from: 390, to: 330, length: 0.15, volume: 0.3 },  // daha tiz "bup"
  wrong: [
  { wave: 'square', from: 220, to: 220, length: 0.12, volume: 0.15 },                         // dı
  { wave: 'square', from: 165, to: 155, length: 0.8, volume: 0.15, hold: 0.3, delay: 0.16 },  // dııınngg
  ], // buzzer
};
let audio;

function unlock() {
  audio ??= new AudioContext();
  audio.resume();
}

function play({ wave, from, to, length, volume, hold, delay = 0 }) {
  unlock();
  const t = audio.currentTime + delay;
  const osc = audio.createOscillator();
  const gain = audio.createGain();

  osc.type = wave;
  osc.frequency.setValueAtTime(from, t);
  osc.frequency.exponentialRampToValueAtTime(to, t + length);

  // Yumuşak giriş ve çıkış, "çıt" sesini önler.
  gain.gain.setValueAtTime(0.001, t);
  gain.gain.exponentialRampToValueAtTime(volume, t + 0.015);
  if (hold) gain.gain.setValueAtTime(volume, t + hold);
  gain.gain.exponentialRampToValueAtTime(0.001, t + length);

  osc.connect(gain).connect(audio.destination);
  osc.start(t);
  osc.stop(t + length);
}

// Tarayıcı sese ancak bir tıklamadan sonra izin verir: "Oyunu başlat".
document.addEventListener('game:start', unlock);
for (const name of Object.keys(SOUNDS)) {
  document.addEventListener(`game:${name}`, () => [SOUNDS[name]].flat().forEach(play));
}