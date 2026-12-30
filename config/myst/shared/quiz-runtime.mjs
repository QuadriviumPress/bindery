// Shared by books with generated chapter reviews. All staging stays under .generated.
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { cpSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { unzipSync } from 'fflate';
import { buildH5p } from '@quadriviumpress/myst-media/prepare-h5p.mjs';

const digest = '50d24a72deafa2665f8782cf71b206006d481a50c713907c23f73d06bc464540';
const bytes = readFileSync('h5p/runtime-v1.zip');
if (createHash('sha256').update(bytes).digest('hex') !== digest) {
  throw new Error('Unexpected H5P runtime archive. Restore the pinned runtime-v1.zip.');
}
mkdirSync('.generated', { recursive: true });
const source = mkdtempSync('.generated/quiz-');
try {
  for (const [name, data] of Object.entries(unzipSync(bytes))) {
    const file = join(source, 'libraries', name);
    mkdirSync(dirname(file), { recursive: true });
    writeFileSync(file, data);
  }
  for (const dir of ['libraries', 'content', 'packages']) {
    if (existsSync('h5p/' + dir)) {
      for (const name of readdirSync('h5p/' + dir)) {
        const input = join('h5p', dir, name);
        if (dir === 'content' && !existsSync(join(input, 'h5p.json')) &&
            !readdirSync(input, { recursive: true, withFileTypes: true }).some(entry => entry.isFile())) continue;
        cpSync(input, join(source, dir, name), { recursive: true, force: false, errorOnExist: true });
      }
    }
  }
  execFileSync(process.execPath, ['scripts/generate-h5p-quizzes.mjs', '--prepare', source], { stdio: 'inherit' });
  buildH5p({
    source, output: '.generated/h5p',
    runtime: 'node_modules/@quadriviumpress/myst-media/h5p',
    player: 'node_modules/h5p-standalone/dist'
  });
} finally {
  rmSync(source, { recursive: true, force: true });
}
