// Builds the district analysis (kreis.html) as one HTML file: code, styles, fonts, logo and data inline.
// The file opens with a double click (file://) and needs no web server. The other pages are not part
// of it, so the navigation and all links to them are left out.
// Usage: npm run build:single  ->  dist-single/defi-luecke.html
//        node scripts/build-single.mjs <folder>  ->  <folder>/defi-luecke.html
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { build } from 'vite';

const web = resolve(import.meta.dirname, '..');
const outDir = resolve(process.argv[2] ?? join(web, 'dist-single'));

// ---------------------------------------------------------------- page

const dataUrl = (file) => {
  const type = file.endsWith('.svg') ? 'image/svg+xml' : 'image/png';
  return `data:${type};base64,${readFileSync(join(web, 'public', file)).toString('base64')}`;
};
const standalone = {
  name: 'standalone-page',
  transformIndexHtml: {
    order: 'pre',
    handler: (html) =>
      html
        .replace(/<nav class="shell-nav"[^]*?<\/nav>/, '')
        .replace(/<button class="shell-menu"[^]*?<\/button>/, '')
        .replace(/<a class="shell-brand"[^>]*>([^]*?)<\/a>/, '<span class="shell-brand">$1</span>')
        .replace('alt="Defi-Lücke, zur Karte"', 'alt="Defi-Lücke"')
        .replace(/<(a|p) class="site-link"[^]*?<\/\1>/g, '')
        .replace(/(src|href)="\/(brand\/[^"]+)"/g, (_, attr, file) => `${attr}="${dataUrl(file)}"`),
  },
};
const { output } = await build({
  root: web,
  configFile: false,
  base: './',
  logLevel: 'warn',
  plugins: [standalone],
  build: {
    write: false,
    assetsInlineLimit: Infinity, // fonts and images become data: URLs
    cssCodeSplit: false,
    modulePreload: false,
    rollupOptions: { input: join(web, 'kreis.html'), output: { inlineDynamicImports: true } },
  },
});
const file = (name) => {
  const f = output.find((x) => x.fileName === name);
  return f.type === 'chunk' ? f.code : String(f.source);
};

// ---------------------------------------------------------------- data: regions with a name (data/de belongs to the Germany map)

const readData = (path) => JSON.parse(readFileSync(join(web, 'public/data', path), 'utf8'));
const regions = readData('regions.json').regions.filter((r) => r.name);
if (!regions.length) throw new Error('Keine Kreisdaten in public/data – zuerst export-web ausführen.');
const data = { 'regions.json': { regions } }; // keys = path below data/, see src/data.ts
for (const { key } of regions) {
  for (const name of readdirSync(join(web, 'public/data', key)).filter((n) => n.endsWith('json'))) data[`${key}/${name}`] = readData(`${key}/${name}`);
}
const dataScript = `<script>window.__DEFI_DATA__=${JSON.stringify(data).replaceAll('<', '\\u003c')};</script>`;

// ---------------------------------------------------------------- one file (a module loaded via src= is blocked on file://)

const html = file('kreis.html')
  .replace(/<link rel="stylesheet"[^>]*href="\.\/([^"]+)"[^>]*>/g, (_, name) => `<style>\n${file(name)}</style>`)
  .replace(
    /<script type="module"[^>]*src="\.\/([^"]+)"[^>]*><\/script>/g,
    (_, name) => `${dataScript}\n<script type="module">\n${file(name).replaceAll('</script', '<\\/script')}</script>`,
  );
const left = html.match(/(?:src|href)="(?:\.?\/|[\w-]+\.html)[^"]*"|url\((?!["']?(?:data:|#))[^)]*\)/);
if (left) throw new Error(`Nicht eingebettet: ${left[0]}`);
if (!html.includes('__DEFI_DATA__=')) throw new Error('Skript nicht gefunden, Daten fehlen.');

mkdirSync(outDir, { recursive: true });
const out = join(outDir, 'defi-luecke.html');
writeFileSync(out, html);
console.log(`Geschrieben: ${out} (${(Buffer.byteLength(html) / 1e6).toFixed(1)} MB, ${Object.keys(data).length} Datendateien)`);
