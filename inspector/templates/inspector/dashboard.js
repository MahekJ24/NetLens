const root = document.documentElement;
const theme = document.querySelector('#theme');
function applyTheme(light) {
  root.classList.toggle('light', light);
  theme.textContent = light ? '☾' : '☼';
  theme.title = light ? 'Use dark theme' : 'Use light theme';
  theme.setAttribute('aria-label', theme.title);
}
applyTheme(matchMedia('(prefers-color-scheme: light)').matches);
try {
  if (localStorage.netlensTheme) applyTheme(localStorage.netlensTheme === 'light');
} catch {}
theme.onclick = () => {
  const light = !root.classList.contains('light');
  applyTheme(light);
  try { localStorage.netlensTheme = light ? 'light' : 'dark'; } catch {}
};
const extra = document.querySelector('#extra');
const form = document.querySelector('form');
extra.onclick = () => {
  const active = extra.getAttribute('aria-pressed') !== 'true';
  extra.setAttribute('aria-pressed', String(active));
  form.elements.extended.value = active ? 'on' : 'off';
};
form.onsubmit = () => {
  form.querySelector('.primary').textContent = 'Checking…';
};
window.addEventListener('pageshow', () => {
  form.querySelector('.primary').textContent = 'Inspect';
  extra.setAttribute('aria-pressed', String(form.elements.extended.value === 'on'));
});
const controls = document.querySelectorAll('[data-toggle]');
function show(button, visible) {
  button.setAttribute('aria-pressed', String(visible));
  document.querySelectorAll('[data-part="'+button.dataset.toggle+'"]').forEach(el => el.hidden = !visible);
}
controls.forEach(button => {
  button.onclick = () => show(button,button.getAttribute('aria-pressed') !== 'true');
});
document.querySelector('#reset')?.addEventListener('click', () => controls.forEach(button => show(button,true)));
const hops = [...document.querySelectorAll('article')];
function selectHop(index) {
  hops.forEach((hop,i) => hop.hidden = i !== index);
  if (index !== hops.length - 1) {
    controls.forEach(button => button.hidden = !hops[index].querySelector('[data-part="'+button.dataset.toggle+'"]'));
  } else controls.forEach(button => button.hidden = false);
}
if (hops.length) selectHop(hops.length - 1);
hops.forEach((hop,index) => hop.querySelectorAll('[data-step]').forEach(button => {
  button.onclick = () => {
    const next = index + Number(button.dataset.step);
    selectHop(next);
    hops[next].querySelector('h1').focus({preventScroll:true});
  };
}));
