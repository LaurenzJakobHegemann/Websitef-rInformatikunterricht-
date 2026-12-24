import { defineConfig } from 'vite';

// base './' = relative asset paths, so the build also works in a GitHub Pages subfolder.
export default defineConfig({
  base: './',
  build: {
    outDir: 'dist',
    sourcemap: false,
    rollupOptions: {
      input: {
        karte: 'index.html', // Germany map (start page)
        kreis: 'kreis.html', // district analysis Bernkastel-Wittlich
        melden: 'melden.html',
        methodik: 'methodik.html',
        deutschland: 'deutschland.html', // redirect for old links
      },
    },
  },
});
