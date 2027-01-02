// Share only this invocation's diagnostics. Standalone validators still build.
const { runMystCommand } = require('../shared-utils');
const references = require('./validate-references');
const images = require('./validate-images');

const html = runMystCommand(['npx', 'myst', 'build', '--html', '--check-links']);
process.exitCode = references.main(html) || images.main(html);
