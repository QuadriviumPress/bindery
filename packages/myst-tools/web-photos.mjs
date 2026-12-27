// Generate web derivatives only for explicitly selected photographs.
import sharp from 'sharp';
import { stat, readFile, writeFile } from 'node:fs/promises';
import { extname } from 'node:path';

export async function webPhoto(source) {
  const ext = extname(source);
  if (!/^\.jpe?g$/i.test(ext)) throw new Error('Expected a JPEG photograph: ' + source);
  const target = source.slice(0, -ext.length) + '.avif';
  const original = (await stat(source)).size;
  const image = await sharp(source).autoOrient()
    .resize({ width: 1600, withoutEnlargement: true })
    .avif({ quality: 60 }).toBuffer();
  // Preserve the timestamp on repeat runs. MyST can otherwise publish a
  // second copy under a new URL even when the encoded bytes are unchanged.
  const previous = await readFile(target).catch(error => {
    if (error.code !== 'ENOENT') throw error;
  });
  if (!previous?.equals(image)) await writeFile(target, image);
  console.log(source, '→', target, original, '→', image.length, 'bytes');
}

export async function convertPhotos(files) {
  if (!files.length) throw new Error('Usage: node scripts/web-photos.mjs photo.jpg [...]');
  for (const file of files) await webPhoto(file);
}
