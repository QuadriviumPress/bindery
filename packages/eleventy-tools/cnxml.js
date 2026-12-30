// Site verification shared by the OpenStax (CNXML) books.
import fs from 'node:fs';
import path from 'node:path';
import * as cheerio from 'cheerio';
import { book } from './book.js';

function hrefUnderBase(href, baseUrl) {
  if (baseUrl === '/') {
    // Root-hosted: accept any same-origin root-relative path, but not //…
    return href.startsWith('/') && !href.startsWith('//');
  }
  return href.startsWith(baseUrl);
}

function stripBase(href, baseUrl) {
  if (baseUrl === '/') return href.replace(/^\//, '');
  // Match the historical slice(length - 1) behavior: keep then drop a leading /
  return href.slice(baseUrl.length - 1).replace(/^\//, '');
}

/**
 * Check a built CNXML site: page counts, links, fragments, media, leaked
 * source markup, numbering, canonical links, search records and spot checks.
 *
 * `volumes` maps each volume slug to its page count. `canonicals` counts pages
 * repeated across volumes and `abstracts` counts learning-objective boxes.
 * Each spot check is { page, name, ok(html) }.
 */
export function verifyCnxml(expected) {
  const { volumes, canonicals: expectedCanonicals, abstracts: expectedAbstracts } = expected;
  const expectedTotal = Object.values(volumes).reduce((sum, count) => sum + count, 0);
  const baseUrl = book.pathPrefix;
  const siteRoot = path.resolve('_site');

  let failures = 0;
  const fail = msg => {
    failures++;
    console.error(`  ✗ ${msg}`);
  };
  const pass = msg => console.log(`  ✓ ${msg}`);

  if (!fs.existsSync(siteRoot)) {
    console.error(`Error: Site directory not found: ${siteRoot}`);
    console.error('Run Eleventy build first: npm run build');
    process.exitCode = 1;
    return;
  }

  console.log(`Site directory: ${siteRoot}`);
  console.log(`Base URL:       ${baseUrl}\n`);

  function readPage(rel) {
    return fs.readFileSync(path.join(siteRoot, rel), 'utf8');
  }

  const existsAsPage = (href, hrefBase = baseUrl) => {
    if (!hrefUnderBase(href, hrefBase)) return false;
    const p = stripBase(href, hrefBase);
    const file = p.endsWith('.html') ? p : path.join(p, 'index.html');
    return fs.existsSync(path.join(siteRoot, file));
  };

  // ---------- 1. page counts ----------
  console.log('Page counts');
  let total = 0;
  for (const [slug, expected] of Object.entries(volumes)) {
    const volDir = path.join(siteRoot, slug);
    if (!fs.existsSync(volDir)) {
      fail(`${slug}: directory missing`);
      continue;
    }
    const pages = fs
      .readdirSync(volDir, { withFileTypes: true })
      .filter(d => d.isDirectory()).length;
    total += pages;
    if (pages === expected) pass(`${slug}: ${pages} pages`);
    else fail(`${slug}: expected ${expected} pages, found ${pages}`);
  }
  if (total === expectedTotal) pass(`${expectedTotal} content pages total`);
  else fail(`expected ${expectedTotal} content pages, found ${total}`);

  // ---------- 2/3/4. link, media, and leak checks over all pages ----------
  console.log('Scanning pages (links, media, CNXML leaks, numbering)...');
  const htmlFiles = fs
    .globSync('**/*.html', { cwd: siteRoot })
    .filter(file => !file.startsWith('assets/'));

  const idsByPage = new Map(); // outputPath -> Set(ids)
  const linksByPage = new Map(); // outputPath -> [{href}]
  const canonicals = new Map(); // outputPath -> canonical href
  const abstracts = new Set();
  const chapterNumbers = new Map(); // "vol/ch" -> { figure: [..], equation: [..] }

  let leaks = 0;
  let mediaMissing = 0;

  for (const rel of htmlFiles) {
    const html = readPage(rel);

    // CNXML leaks
    if (/<para[\s>]|<emphasis[\s>]|<m:/.test(html)) {
      leaks++;
      if (leaks <= 3) fail(`CNXML leak in ${rel}`);
    }

    const $ = cheerio.load(html);

    const ids = new Set();
    $('[id]').each((_, el) => ids.add($(el).attr('id')));
    idsByPage.set(rel, ids);

    const links = [];
    $('a[href]').each((_, el) => links.push($(el).attr('href')));
    linksByPage.set(rel, links);

    if ($('.abstract').length > 0) abstracts.add(rel);

    const canonical = $('link[rel="canonical"]').attr('href');
    if (canonical) canonicals.set(rel, canonical);

    $('img[src]').each((_, el) => {
      const src = $(el).attr('src');
      const m = src.match(/\/media\/(.+)$/);
      if (m && !fs.existsSync(path.join(siteRoot, 'media', decodeURIComponent(m[1])))) {
        mediaMissing++;
        if (mediaMissing <= 5) fail(`missing media ${m[1]} referenced from ${rel}`);
      }
    });

    // numbering sequences per chapter (content pages only)
    const volMatch = rel.match(/^([^/]+)\/((\d+)-[^/]*)\/index\.html$/);
    if (volMatch && volMatch[1] in volumes) {
      const key = `${volMatch[1]}/ch${volMatch[3]}`;
      if (!chapterNumbers.has(key)) chapterNumbers.set(key, { figure: [], equation: [] });
      const bucket = chapterNumbers.get(key);
      $('.figure-number').each((_, el) => {
        const m2 = $(el)
          .text()
          .match(/Figure (\d+)\.(\d+)/);
        if (m2) bucket.figure.push([volMatch[2], parseInt(m2[2], 10)]);
      });
      $('.equation-number').each((_, el) => {
        const m2 = $(el)
          .text()
          .match(/^(\d+)\.(\d+)$/);
        if (m2) bucket.equation.push([volMatch[2], parseInt(m2[2], 10)]);
      });
    }
  }

  if (leaks === 0) pass('no CNXML leaks in output');
  if (mediaMissing === 0) pass('all referenced media files exist');

  // internal links + fragments
  let brokenLinks = 0;
  let brokenFragments = 0;
  for (const [rel, links] of linksByPage) {
    for (const href of links) {
      if (!hrefUnderBase(href, baseUrl)) continue; // external / same-page fragments
      const [pagePart, fragment] = href.split('#');
      if (!existsAsPage(pagePart)) {
        brokenLinks++;
        if (brokenLinks <= 5) fail(`broken link ${href} in ${rel}`);
        continue;
      }
      if (fragment) {
        const p = stripBase(pagePart, baseUrl);
        const file = p.endsWith('.html') ? p : path.join(p, 'index.html');
        const ids = idsByPage.get(file);
        if (ids && !ids.has(decodeURIComponent(fragment))) {
          brokenFragments++;
          if (brokenFragments <= 5) fail(`broken fragment ${href} in ${rel}`);
        }
      }
    }
  }
  if (brokenLinks === 0) pass('all internal links resolve');
  if (brokenFragments === 0) pass('all link fragments resolve to ids');

  // same-page fragments (#id)
  let brokenLocal = 0;
  for (const [rel, links] of linksByPage) {
    const ids = idsByPage.get(rel);
    for (const href of links) {
      if (!href.startsWith('#')) continue;
      const id = decodeURIComponent(href.slice(1));
      if (!ids.has(id)) {
        brokenLocal++;
        if (brokenLocal <= 5) fail(`broken same-page fragment ${href} in ${rel}`);
      }
    }
  }
  if (brokenLocal === 0) pass('all same-page fragments resolve');

  // ---------- 5. numbering sequences ----------
  let numberingBad = 0;
  for (const [key, bucket] of chapterNumbers) {
    for (const kind of ['figure', 'equation']) {
      const nums = bucket[kind].map(x => x[1]);
      if (nums.length === 0) continue;
      const unique = new Set(nums);
      const sorted = [...unique].sort((a, b) => a - b);
      const max = sorted[sorted.length - 1];
      if (unique.size !== nums.length || sorted.length !== max || sorted[0] !== 1) {
        numberingBad++;
        if (numberingBad <= 5) fail(`${key}: ${kind} numbers not 1..${max} without gaps/dupes`);
      }
    }
  }
  if (numberingBad === 0) pass('figure/equation numbers sequential per chapter');

  // ---------- 5b. canonical links on duplicated shared pages ----------
  let canonicalBad = 0;
  for (const [rel, href] of canonicals) {
    if (!href.startsWith(book.origin + book.canonicalPath)) {
      canonicalBad++;
      fail(`canonical ${href} in ${rel} is not under ${book.origin}${book.canonicalPath}`);
      continue;
    }
    const target = href.slice(book.origin.length);
    if (!existsAsPage(target, book.canonicalPath)) {
      canonicalBad++;
      fail(`canonical ${href} in ${rel} does not resolve to an emitted page`);
    } else if (path.join(stripBase(target, book.canonicalPath), 'index.html') === rel) {
      canonicalBad++;
      fail(`canonical in ${rel} points at itself`);
    }
  }
  if (canonicals.size === expectedCanonicals && canonicalBad === 0) {
    pass(
      expectedCanonicals === 0
        ? 'no duplicated shared pages (single-volume book)'
        : `${expectedCanonicals} duplicated shared pages carry a valid canonical link`
    );
  } else if (canonicals.size !== expectedCanonicals) {
    fail(`expected ${expectedCanonicals} canonical links, found ${canonicals.size}`);
  }

  // ---------- 5b. search index URLs resolve to emitted pages ----------
  const searchIndexPath = path.join(siteRoot, 'search_index.json');
  if (fs.existsSync(searchIndexPath)) {
    const searchIndex = JSON.parse(fs.readFileSync(searchIndexPath, 'utf8'));
    const storedDocs = Object.values(searchIndex.index?.storedFields ?? {});
    let indexBad = 0;
    for (const doc of storedDocs) {
      if (!doc.url || /index\.html$/.test(doc.url) || !existsAsPage(doc.url)) {
        indexBad++;
        if (indexBad <= 5) fail(`search index URL does not resolve: ${doc.url}`);
      }
    }
    if (storedDocs.length === expectedTotal && indexBad === 0) {
      pass(`search index has ${expectedTotal} documents with resolvable URLs`);
    } else if (storedDocs.length !== expectedTotal) {
      fail(`expected ${expectedTotal} search documents, found ${storedDocs.length}`);
    }
  } else {
    fail('search_index.json missing');
  }

  // ---------- 6. learning objectives ----------
  if (abstracts.size === expectedAbstracts) {
    pass(
      expectedAbstracts === 0
        ? 'no learning-objectives boxes (source abstracts are empty)'
        : `${expectedAbstracts} pages with learning-objectives boxes`
    );
  } else fail(`expected ${expectedAbstracts} pages with .abstract, found ${abstracts.size}`);

  // ---------- 7. spot checks ----------
  for (const { page, name, ok } of expected.spotChecks) {
    if (ok(readPage(`${page}/index.html`))) pass(name);
    else fail(`spot check failed: ${name}`);
  }

  for (const f of [
    'SUMMARY.html',
    'summary.json',
    'index.html',
    'offline.html',
    'manifest.webmanifest',
    'sw.js',
    'search_index.json',
    'assets/icons/icon-192.png',
    'assets/icons/icon-512.png',
    'assets/js/vendor/minisearch.js',
    'assets/js/mathjax/fonts/mathjax-newcm-font/chtml.js',
  ]) {
    if (fs.existsSync(path.join(siteRoot, f))) pass(`${f} emitted`);
    else fail(`${f} missing`);
  }

  console.log(failures === 0 ? '\nAll checks passed.' : `\n${failures} check(s) FAILED.`);
  if (failures) process.exitCode = 1;
}
