#!/usr/bin/env node
/**
 * CLI entry point for finding unreferenced images.
 *
 * Status: UTILITY - Maintenance script
 *     Run via: npm run images:find-unreferenced / npm run images:find-unreferenced -- --dry-run
 *
 * The implementation lives in ../validation/validate-images.js.
 */

const images = require('../validation/validate-images');

if (require.main === module) {
  process.exit(images.main());
}

module.exports = images;
