// Facts about the current book, generated from the Bindery catalog into
// .bindery/book.json. Commands and Eleventy both run from the book root.
import { readFileSync } from 'node:fs';

const facts = JSON.parse(readFileSync('.bindery/book.json', 'utf8'));
const site = new URL(facts.siteUrl);

export const book = Object.freeze({
  ...facts,
  origin: site.origin,
  // Canonical deployment without a trailing slash, for absolute links.
  baseUrl: facts.siteUrl.replace(/\/+$/, ''),
  // Path of the canonical deployment, whatever host this build targets.
  canonicalPath: site.pathname,
  // Vercel serves the site at a domain root and sets VERCEL itself.
  pathPrefix: process.env.VERCEL ? '/' : site.pathname,
});
