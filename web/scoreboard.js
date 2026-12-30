// Oyun olaylarını dinler, puanı hesaplar ve en iyi 10 kaydı localStorage'da tutar.
const POINTS = [4, 5, 6, 7]; // 1-4. aşamada her doğru cevabın puanı
const KEY = 'scoreboard', LIMIT = 10;
const $ = s => document.querySelector(s);
const input = $('#player'), status = $('#score');
let player = '', score = 0;

function load() {
  try {
    const list = JSON.parse(localStorage.getItem(KEY));
    return Array.isArray(list) ? list : [];
  } catch { return []; }
}

function addRow(body, values) {
  const row = body.insertRow();
  for (const value of values) row.insertCell().textContent = value;
}

function render(list) {
  const body = $('#board');
  body.replaceChildren();
  for (const record of list) {
    // Aynı puan, aynı sıra (1, 1, 3 ...)
    const rank = list.findIndex(r => r.score === record.score) + 1;
    addRow(body, [rank, record.name, record.score]);
  }
}

export function requireName() {
  if (input.value.trim()) return true;
  $('#game').textContent = 'Önce sayfanın altına ismini yaz.';
  input.focus();
  input.scrollIntoView({ behavior: 'smooth', block: 'center' });
  return false;
}

document.addEventListener('game:start', () => {
  player = input.value.trim();
  score = 0;
  input.disabled = true;
  status.textContent = 'Puan: 0';
});

document.addEventListener('game:correct', e => {
  score += POINTS[e.detail] ?? 0;
  status.textContent = `Puan: ${score}`;
});

document.addEventListener('game:end', () => {
  input.disabled = false;
  if (!score) return;
  const list = [...load(), { name: player, score }]
    .sort((a, b) => b.score - a.score)
    .slice(0, LIMIT);
  try { localStorage.setItem(KEY, JSON.stringify(list)); }
  catch { status.textContent = `Puan: ${score} (kaydedilemedi)`; }
  render(list);
});

POINTS.forEach((point, i) => addRow($('#points'), [i + 1, point]));
render(load());