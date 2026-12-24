import { defineConfig } from 'vite';

// base './' = relative asset paths, so the build also works in a GitHub Pages subfolder.
// Two pages: index.html (district analysis) and deutschland.html (nationwide map).
export default defineConfig({
  base: './',
  build: {
    outDir: 'dist',
    sourcemap: false,
    rollupOptions: {
      input: {
        main: 'index.html',
        deutschland: 'deutschland.html',
      },
    },
  },
});
