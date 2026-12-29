// Structural checks shared by QuadriviumPress MyST textbooks.
//
// Run `myst-tools structure` from a book root. Checks that only make sense for
// one book belong in its `check:project` script instead of a copy of this file.
import fs from 'node:fs';
import path from 'node:path';
import { parse } from 'yaml';

const REQUIRED_FIELDS = ['title', 'short_title', 'description', 'authors', 'license', 'open_access',
  'github', 'keywords', 'toc'];
const CONTENT_FOLDERS = ['chapters', 'front', 'back', 'appendices'];
const ARTIFACTS = {
  'image-not-found': /image-not-found/g,
  'raw \\includegraphics': /\\includegraphics/g,
  'raw \\section': /\\section\b/g,
  'unexpanded \\PageIndex': /\\PageIndex/g,
  'unresolved \\ref': /\\(?:eq)?ref\{/g,
  'replacement character': /\ufffd/g,
  'control or private-use character': /[\0-\x08\x0b\x0c\x0e-\x1f\ue000-\uf8ff]/g
};
// Directive bodies that hold source code or another language, not Markdown.
const LITERAL = /^(?:code(?:-block|-cell)?|sourcecode|raw(?::.*)?|mermaid|literalinclude|bibliography)$/;

/** Blank page frontmatter apart from the page label, keeping line numbers.
 * Notebooks use `name:` there for the kernel, which is not a label. */
function blankFrontmatter(text) {
  const match = /^---\r?\n[\s\S]*?\r?\n---(?=\r?\n|$)/.exec(text);
  if (!match) return text;
  return match[0].split('\n').map(line => (line.startsWith('label:') ? line : '')).join('\n') +
    text.slice(match[0].length);
}

/** Follow nested directives and code fences.
 *
 * `text` is the page without code. `prose` also leaves out math, so chemical
 * brackets such as `[Fe](aq)` do not look like links. */
export function scan(source) {
  const directives = [], problems = [], text = [], prose = [], stack = [];
  source.split(/\r?\n/).forEach((line, index) => {
    const number = index + 1;
    const top = stack.at(-1);
    // A fence can open on the first line of a list item.
    const [, fence, rest] = /^\s*(?:(?:[-*+]|\d+[.)])\s+)*(`{3,}|~{3,}|:{3,})(.*)$/.exec(line) ?? [];
    const literal = top?.literal;
    if (top && !literal && top.inOptions) {
      const option = /^\s*:([\w-]+):[ \t]*(.*?)\s*$/.exec(line) ??
        (top.yaml && /^\s*([\w-]+):[ \t]*(.*?)\s*$/.exec(line));
      if (/^\s*---\s*$/.test(line)) {
        if (top.yaml) top.inOptions = false; else top.yaml = true;
      } else if (option) top.options[option[1]] = option[2];
      else if (!top.yaml) top.inOptions = false;
    }
    if (fence && top && !rest.trim() && fence[0] === top.char && fence.length >= top.length) {
      stack.pop();
    } else if (fence && !literal && !(fence[0] === '`' && rest.includes('`'))) {
      const [, name, argument = ''] = /^\s*\{([^}]+)\}\s*(.*?)\s*$/.exec(rest) ?? [];
      if (fence[0] === ':' && !rest.trim()) problems.push(`${number}: closing fence ${fence} has no opener`);
      else if (name || fence[0] !== ':') {
        const entry = { name, argument, options: {}, line: number, char: fence[0], length: fence.length,
          literal: !name || LITERAL.test(name), math: name === 'math', inOptions: Boolean(name) };
        stack.push(entry);
        if (name) directives.push(entry);
      }
    } else if (literal) {
      text.push('');
      prose.push('');
      return;
    }
    text.push(line);
    prose.push(stack.some(entry => entry.math) ? '' : line);
  });
  for (const { char, length, line } of stack) problems.push(`${line}: fence ${char.repeat(length)} is never closed`);
  const withoutCode = prose.join('\n').replace(/(?<!`)(`+)(?!`)[^\n]*?(?<!`)\1(?!`)/g, '');
  return {
    directives, problems, text: text.join('\n'), dollars: withoutCode,
    // Display math ends at a blank line at the latest, so $a$$b$ cannot start one.
    prose: withoutCode.replace(/\$\$(?:(?!\n[ \t]*\n)[\s\S])*?\$\$|(?<!\\)\$[^$\n]*(?<!\\)\$/g, '')
  };
}

/** Return the destination that starts at `(`, allowing balanced parentheses,
 * angle brackets and a title. */
function destination(text, start) {
  let depth = 0;
  for (let i = start; i < text.length && text[i] !== '\n'; i++) {
    if (text[i] === '(') depth++;
    else if (text[i] === ')' && --depth === 0) {
      return text.slice(start + 1, i).trim().replace(/\s+(?:"[^"]*"|'[^']*')$/, '').replace(/^<(.*)>$/, '$1');
    }
  }
}

/** Every link and image in `prose`, with the alt text of images. */
export function links(prose) {
  const found = [];
  for (const match of prose.matchAll(/(?<!\\)\]\(/g)) {
    const target = destination(prose, match.index + 1);
    const label = /(!?)\[([^[\]]*(?:\[[^\]]*\][^[\]]*)*)$/.exec(prose.slice(0, match.index).slice(-2000));
    if (target !== undefined) found.push({ target, alt: label?.[1] ? label[2].trim() : undefined });
  }
  for (const [, target] of prose.matchAll(/^\[(?!\^)[^\]\n]+\]:[ \t]+(\S+)/gm)) found.push({ target });
  for (const [, target] of prose.matchAll(/\b(?:src|href)=["']([^"']+)["']/g)) found.push({ target });
  return found;
}

export function labelsIn(text) {
  const pattern = new RegExp([
    /^[ \t]*\(([^)\n]+)\)=/, /^[ \t]*:?(?:label|name):[ \t]*(\S+)/,
    /^[ \t]*\$\$[ \t]*\(([^)\s]+)\)[ \t]*$/, /\\label\{([^}]+)\}/
  ].map(part => part.source).join('|'), 'gm');
  return [...text.matchAll(pattern)].map(match => match.slice(1).find(Boolean).replace(/^(["'])(.*)\1$/, '$2'));
}

/** Compare footnote markers with definitions. MyST drops either one silently. */
export function footnoteProblems(prose) {
  const defined = new Set([...prose.matchAll(/^[ \t]*\[\^([^\]\s]+)\]:/gm)].map(match => match[1]));
  const used = new Set([...prose.replace(/^[ \t]*\[\^[^\]\s]+\]:/gm, '').matchAll(/\[\^([^\]\s]+)\]/g)]
    .map(match => match[1]));
  return {
    undefined: [...used].filter(note => !defined.has(note)).map(note => `[^${note}] has no definition`),
    unused: [...defined].filter(note => !used.has(note)).map(note => `[^${note}] is never used`)
  };
}

/** Markup that builds but gives bad captions or links in print. */
function printProblems({ directives, text }, source) {
  const lines = source.split('\n');
  const problems = directives.filter(({ name, options, line, length, char }) => {
    if (name !== 'figure' || options.alt) return false;
    const close = lines.findIndex((other, i) => i >= line && other.trim() === char.repeat(length));
    return lines.slice(line, close < 0 ? undefined : close).some(other => /^\s*:alt:/.test(other));
  }).map(({ line }) => `${line}: figure alt is outside the option block`);
  for (const match of text.matchAll(/^[ \t]*\(tbl-[^)]+\)=\n[ \t]*\*\*Table/gm)) {
    problems.push(`${text.slice(0, match.index).split('\n').length}: table label targets a paragraph`);
  }
  return problems;
}

const isFile = file => fs.statSync(file, { throwIfNoEntry: false })?.isFile() ?? false;
const walk = folder => (fs.existsSync(folder)
  ? fs.readdirSync(folder, { recursive: true, withFileTypes: true })
    .filter(entry => entry.isFile()).map(entry => path.join(entry.parentPath, entry.name)).sort()
  : []);
const tocFiles = entries => (entries ?? []).flatMap(({ file, children }) => [...(file ? [file] : []), ...tocFiles(children)]);

function decode(value) {
  try { return decodeURIComponent(value); } catch { return value; }
}

export function checkStructure(root, options = {}) {
  const errors = [], warnings = [], notes = [];
  const check = (problems, message, list = errors) => {
    const count = problems.length;
    if (!count) notes.push(`ok      ${message}`);
    else {
      const sample = problems.slice(0, 10).join('; ') + (count > 10 ? `; and ${count - 10} more` : '');
      list.push(`${list === errors ? 'FAILED ' : 'warning'} ${message} (${sample})`);
    }
  };
  const relative = file => path.relative(root, file);
  const config = path.join(root, 'myst.yml');
  if (!isFile(config)) return { errors: ['FAILED  myst.yml is missing'], warnings, notes };
  const configText = fs.readFileSync(config, 'utf8');
  const { project = {} } = parse(configText);

  check(REQUIRED_FIELDS.filter(key => project[key] === undefined && !(key === 'authors' && project.author)),
    'required myst.yml project fields present');
  check(project.open_access === true ? [] : [`found ${project.open_access}`], 'open_access is true');
  check(isFile(path.join(root, 'SOURCES.md')) ? [] : ['missing'], 'SOURCES.md present');
  const readme = path.join(root, 'README.md');
  check(['LICENSE-CONTENT.md', 'LICENSE', 'LICENSE.txt'].some(name => isFile(path.join(root, name))) ||
    (isFile(readme) && /^##+\s+.*license/im.test(fs.readFileSync(readme, 'utf8'))) ? [] : ['missing'],
  'content license documented at repo root');

  const toc = tocFiles(project.toc);
  check(toc.length ? toc.filter(file => !isFile(path.join(root, file))) : ['empty'], 'every toc file exists');
  const folders = CONTENT_FOLDERS.flatMap(name => (fs.existsSync(path.join(root, name))
    ? fs.readdirSync(path.join(root, name)).filter(file => file.endsWith('.md')).sort().map(file => `${name}/${file}`)
    : []));
  // A page outside the TOC never reaches the site, and MyST does not say so.
  const listed = new Set(toc.map(file => path.normalize(file)));
  check(folders.filter(file => !listed.has(file)), 'every page in the content folders is in the toc');
  const chapters = files => files.filter(file => file?.startsWith('chapters/'));
  for (const entry of [project.exports ?? []].flat().filter(({ id, articles }) => id === 'book' && articles)) {
    const printed = chapters(entry.articles.map(article => (typeof article === 'string' ? article : article.file)));
    const site = chapters(toc);
    check(printed.join() === site.join() ? [] : [
      ...site.filter(file => !printed.includes(file)).map(file => `${file} is not printed`),
      ...printed.filter(file => !site.includes(file)).map(file => `${file} is not on the site`),
      'compare the two lists'
    ], `the ${entry.id} export prints the site's chapters in order`);
  }

  const files = [...new Set([...toc.filter(file => file.endsWith('.md')).map(file => path.normalize(file)), ...folders,
    ...walk(path.join(root, 'content')).filter(file => file.endsWith('.md')).map(relative)])]
    .filter(file => isFile(path.join(root, file)));
  const pages = new Map(files.map(file => {
    const source = fs.readFileSync(path.join(root, file), 'utf8');
    const body = blankFrontmatter(source);
    const page = scan(body);
    return [file, { ...page, source, body, labels: labelsIn(page.text), links: links(page.prose) }];
  }));
  notes.push(`ok      scanned ${pages.size} markdown files`);
  const each = callback => [...pages].flatMap(([file, page]) => callback(page, file).map(problem => `${file}: ${problem}`));

  // MyST ignores every key in a malformed block instead of failing.
  check(each(({ source }) => {
    const match = /^---\r?\n([\s\S]*?)\r?\n---(?=\r?\n|$)/.exec(source);
    try { if (match) parse(match[1]); return []; } catch (error) { return [error.message.split('\n')[0]]; }
  }), 'page frontmatter is valid YAML');

  const labels = new Map();
  const duplicates = [];
  for (const [file, page] of pages) {
    for (const label of page.labels) {
      if (labels.has(label)) duplicates.push(`${label} in ${labels.get(label)} and ${file}`);
      else labels.set(label, file);
    }
  }
  check(duplicates, `labels are unique (${labels.size} total)`);

  // Headings also answer to an automatic slug.
  const slugs = page => [...page.text.matchAll(/^#{1,6}[ \t]+(.+?)[ \t]*$/gm)].map(([, title]) =>
    title.toLowerCase().replace(/[^\p{L}\p{N}\s-]/gu, '').trim().replace(/\s+/g, '-'));
  let references = 0;
  const dangling = each(page => {
    const targets = [
      ...page.links.filter(({ target }) => target.startsWith('#')).map(({ target }) => target.slice(1)),
      ...page.directives.filter(({ name }) => name === 'solution').map(({ argument }) => argument),
      ...[...page.text.matchAll(/\{(?:num|prf:)?ref\}`(?:[^`<]*<)?([^`>]+)>?`/g)].map(match => match[1].trim())
    ].filter(Boolean);
    references += targets.length;
    return [...new Set(targets)].filter(target => !labels.has(target) && !labels.has(decode(target)));
  });
  check(dangling, `internal references resolve (${references} checked)`);

  const images = new Set();
  const missingImages = [], missingAlt = [], brokenLinks = [];
  let figures = 0;
  // The README is not a page, but its links break in the same way.
  const readmePage = isFile(readme) && !pages.has('README.md')
    ? [['README.md', { directives: [], links: links(scan(fs.readFileSync(readme, 'utf8')).prose) }]] : [];
  for (const [file, page] of [...pages, ...readmePage]) {
    const resolve = target => path.join(root, target.startsWith('/') ? '' : path.dirname(file), target);
    const image = (target, line) => {
      if (/^(?:[a-z][a-z\d+.-]*:|\/\/|#|$)/i.test(target)) return;
      const absolute = resolve(decode(target));
      // MyST picks a format itself for a wildcard such as plot.*
      const matches = absolute.endsWith('.*') && fs.existsSync(path.dirname(absolute))
        ? fs.readdirSync(path.dirname(absolute)).map(name => path.join(path.dirname(absolute), name))
          .filter(name => name.startsWith(absolute.slice(0, -1)))
        : [absolute].filter(isFile);
      matches.forEach(match => images.add(match));
      if (!matches.length) missingImages.push(`${file}${line ? ':' + line : ''} -> ${target}`);
    };
    for (const { name, argument, options: set, line } of page.directives) {
      if (!['figure', 'image'].includes(name) || !argument) continue;
      figures++;
      image(argument, line);
      if (!set.alt) missingAlt.push(`${file}:${line}`);
    }
    for (const { target, alt } of page.links) {
      if (alt !== undefined) {
        figures++;
        image(target);
        if (!alt) missingAlt.push(`${file} -> ${target}`);
        continue;
      }
      if (/^(?:[a-z][a-z\d+.-]*:|\/\/|#)/i.test(target)) continue;
      const [, name, fragment] = /^([^?#]*)(?:\?[^#]*)?(?:#(.*))?$/.exec(target);
      // Without an extension the target is a site address, which MyST checks.
      if (!path.extname(name)) continue;
      const absolute = resolve(decode(name));
      // Print editions are built or downloaded during deployment.
      if (relative(absolute).split(path.sep).includes('exports')) continue;
      if (!isFile(absolute)) brokenLinks.push(`${file} -> ${target}`);
      else if (fragment && pages.has(relative(absolute))) {
        const other = pages.get(relative(absolute));
        if (!other.labels.includes(decode(fragment)) && !slugs(other).includes(decode(fragment))) {
          brokenLinks.push(`${file} -> ${target}`);
        }
      }
    }
  }
  check(missingImages, `referenced images exist (${figures} checked)`);
  check(brokenLinks, 'links to local files resolve');
  check(missingAlt, 'figures and images have alt text');
  check(each(page => footnoteProblems(page.prose).undefined), 'footnote markers have definitions');
  check(each(page => footnoteProblems(page.prose).unused), 'footnote definitions are used',
    options.allowUnusedFootnotes ? warnings : errors);
  check([...pages].flatMap(([file, page]) => page.problems.map(problem => `${file}:${problem}`)),
    'markdown directive fences are balanced');
  check(each(page => Object.entries(ARTIFACTS).flatMap(([name, pattern]) => {
    const hits = page.text.match(pattern)?.length;
    return hits ? [`${hits} × ${name}`] : [];
  })), 'no conversion artifacts in markdown');
  if (options.print) {
    check([...pages].flatMap(([file, page]) => printProblems(page, page.body).map(problem => `${file}:${problem}`)),
      'figure options and table labels render as structured print content');
  }

  // Count any mention, since media directives, H5P and myst.yml name images too.
  const mentions = configText + [...pages.values()].map(({ source }) => source).join('\n');
  const branding = /^(?:favicon|logo|social-card|simulation-placeholder)\b/;
  const onDisk = [path.join(root, 'images'), ...CONTENT_FOLDERS.map(name => path.join(root, name, 'images')),
    path.join(root, 'content')].flatMap(walk)
    .filter(file => /\.(?:avif|gif|jpe?g|pdf|png|svg|webp)$/i.test(file) && !branding.test(path.basename(file)));
  check(onDisk.filter(file => !images.has(file) && !mentions.includes(path.basename(file))).map(relative),
    `every image is used (${onDisk.length} on disk)`, options.unusedImages ? errors : warnings);
  check(each(({ dollars }) => ((dollars.match(/(?<!\\)\$/g)?.length ?? 0) % 2 ? ['odd number of $'] : [])),
    'inline math dollar signs are balanced', warnings);
  return { errors, warnings, notes };
}

export function run(args) {
  const flags = { '--print': 'print', '--no-unused-images': 'unusedImages',
    '--allow-unused-footnotes': 'allowUnusedFootnotes' };
  const unknown = args.filter(argument => !flags[argument]);
  if (unknown.length) throw new Error(`Usage: myst-tools structure [${Object.keys(flags).join('] [')}]`);
  const { errors, warnings, notes } = checkStructure(process.cwd(),
    Object.fromEntries(args.map(argument => [flags[argument], true])));
  console.log([...notes, ...warnings, ...errors].join('\n'));
  console.log(errors.length ? `\n${errors.length} check(s) failed.`
    : `\nAll ${notes.length} checks passed (${warnings.length} warning(s)).`);
  if (errors.length) process.exitCode = 1;
}
