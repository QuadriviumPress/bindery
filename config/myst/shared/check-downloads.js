// Follow each link on the built downloads page to its published file.
// Run after the exports are copied, with the BASE_URL used for the build.
const fs = require('node:fs');
const path = require('node:path');

function checkDownloads(root = '_build/html', base = process.env.BASE_URL || '') {
  const prefix = base.replace(/\/$/, '') + '/';
  const html = fs.readFileSync(path.join(root, 'downloads/index.html'), 'utf8');
  const links = [...html.matchAll(/href="([^"]+\.(?:pdf|docx))"/g)].map(match => match[1]);
  if (!links.length) throw new Error('No links on the downloads page');
  const broken = links.filter(link => {
    const { pathname } = new URL(link, 'https://book.invalid' + prefix + 'downloads/');
    const file = path.join(root, decodeURIComponent(pathname.slice(prefix.length)));
    return !pathname.startsWith(prefix) || !fs.existsSync(file);
  });
  if (broken.length) throw new Error('Broken download links:\n' + broken.join('\n'));
  return links.length;
}

if (require.main === module) console.log('Verified ' + checkDownloads() + ' download links.');
module.exports = { checkDownloads };
