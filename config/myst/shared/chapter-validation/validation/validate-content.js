// Share only this invocation's diagnostics. Standalone validators still build.
const { runMystCommand } = require('../shared-utils');
const references = require('./validate-references');
const images = require('./validate-images');

const html = runMystCommand(['npx', 'myst', 'build', '--html', '--strict', '--check-links']);
const referenceStatus = references.main(html);
const imageStatus = images.main(html);
process.exitCode = html.returnCode || referenceStatus || imageStatus;
