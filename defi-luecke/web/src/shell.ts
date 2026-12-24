// Menu button of the shared page header (small screens). Import once per page.
import './shell.css';

const button = document.querySelector<HTMLButtonElement>('.shell-menu');
const nav = document.querySelector<HTMLElement>('.shell-nav');

if (button && nav) {
  const set = (open: boolean) => {
    nav.classList.toggle('open', open);
    button.setAttribute('aria-expanded', String(open));
  };
  button.addEventListener('click', () => set(!nav.classList.contains('open')));
  document.addEventListener('click', (e) => {
    if (!(e.target as Element).closest('.shell')) set(false);
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && nav.classList.contains('open')) {
      set(false);
      button.focus();
    }
  });
}
