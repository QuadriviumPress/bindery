import { readFileSync } from 'node:fs';
import { unzipSync } from 'fflate';
import sharp from 'sharp';

export async function checkDocx(output) {
  let files;
  try {
    files = unzipSync(readFileSync(output));
  } catch (cause) {
    throw new Error('Unreadable Word archive ' + output, { cause });
  }
  if (!files['word/document.xml']?.length) throw new Error('Missing document in ' + output);
  for (const [name, bytes] of Object.entries(files)) {
    if (!/^word\/media\/.+/.test(name)) continue;
    try {
      // Decode one image at a time. A thumbnail can miss truncated final rows,
      // and calculating statistics adds work without improving this check.
      await sharp(bytes).raw().toBuffer();
    } catch (cause) {
      throw new Error('Unreadable image in ' + output + ' at ' + name, { cause });
    }
  }
}
