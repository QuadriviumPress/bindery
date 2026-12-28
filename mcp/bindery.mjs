import { z } from "zod";
import { resolve, dirname, join } from "node:path";
import { statSync, readdirSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { root, books, book, create, documents, inside } from "./common.mjs";

const { tool, start } = create("bindery");
tool(
  "list_books",
  "Search active books by name, format or topic.",
  { query: z.string().optional() },
  ({ query = "" }) => ({
    books: books
      .filter((b) =>
        [b.name, b.displayName, b.format, ...b.subjectTopics]
          .join(" ")
          .toLowerCase()
          .includes(query.toLowerCase()),
      )
      .map(({ name, displayName, format, deployedUrl }) => ({
        name,
        displayName,
        format,
        deployedUrl,
        local: inside(root, name),
      })),
  }),
);
function check(command, args) {
  const r = spawnSync(command, args, {
    cwd: resolve(root, "bindery"),
    encoding: "utf8",
    timeout: 120000,
    maxBuffer: 4e6,
  });
  if (r.error) throw r.error;
  const output = r.stdout + r.stderr;
  return {
    exitCode: r.status,
    signal: r.signal,
    output: output.slice(0, 20000),
    truncated: output.length > 20000,
  };
}
tool(
  "check_myst_drift",
  "Run Bindery CI drift checks for one MyST book or the entire MyST fleet.",
  { book: book.optional() },
  ({ book }) => {
    if (book && !books.some((b) => b.name === book && b.format === "myst"))
      throw Error("Not a MyST book");
    return check("python3", [
      "-B",
      "scripts/myst_drift.py",
      "--root",
      root,
      "--ci",
      ...(book ? ["--book", book] : []),
    ]);
  },
);
tool(
  "check_book_compliance",
  "Run the shared book compliance audit.",
  { book },
  ({ book }) => {
    if (!inside(root, book)) throw Error("Missing checkout");
    return check("bash", [
      "scripts/check-repo-compliance.sh",
      resolve(root, book),
    ]);
  },
);
function scan(book, figures) {
  const issues = [],
    labels = new Set(),
    refs = [];
  let checked = 0;
  const docs = documents(book);
  for (const { file, text } of docs) {
    for (const [i, line] of text.split(/\r?\n/).entries()) {
      const at = { file, line: i + 1 };
      const label = line.match(/^\s*(?:\(([^)]+)\)=|:label:\s*(\S+))/);
      if (label) labels.add(label[1] || label[2]);
      if (!figures)
        for (const m of line.matchAll(/\{ref\}`([^`]+)`/g))
          refs.push({ ...at, target: m[1].replace(/^.*<(.+)>$/, "$1") });
      const directive = line.match(/^\s*[`:]{3,}\{(?:figure|image)\}\s+(\S+)/);
      const targets = [...line.matchAll(/(!?)\[[^\]]*\]\(([^\s)]+)/g)]
        .filter((m) => Boolean(m[1]) === figures)
        .map((m) => m[2]);
      if (figures && directive) targets.push(directive[1]);
      for (const target of targets) {
        if (/^(?:\w+:|\/\/|#)/.test(target)) continue;
        checked++;
        const path = target.split(/[?#]/)[0];
        const rel = path.startsWith("/") ? path : join(dirname(file), path);
        if (!inside(resolve(root, book), rel)) issues.push({ ...at, target });
      }
    }
  }
  for (const ref of refs) if (!labels.has(ref.target)) issues.push(ref);
  return {
    files: docs.length,
    checked: checked + refs.length,
    candidates: issues.length,
    issues: issues.slice(0, 100),
  };
}
tool(
  "find_broken_references",
  "Screen Markdown local links and MyST ref labels for missing targets. Heuristic, first 100 candidates.",
  { book },
  ({ book }) => scan(book, false),
);
tool(
  "validate_figures",
  "Check local Markdown images and MyST figure/image paths for existence. First 100 candidates.",
  { book },
  ({ book }) => scan(book, true),
);
tool(
  "inspect_exports",
  "Inventory local exports by size and modification time.",
  { book },
  ({ book }) => {
    const dir = resolve(root, book, "exports");
    if (!inside(root, book + "/exports"))
      return { directoryPresent: false, files: [] };
    return {
      directoryPresent: true,
      files: readdirSync(dir)
        .filter((f) => /\.(pdf|docx|epub)$/i.test(f) && inside(dir, f))
        .map((file) => {
          const { size, mtime } = statSync(join(dir, file));
          return { file, bytes: size, mtime };
        }),
    };
  },
);
tool(
  "check_deployments",
  "Check HTTP status at the public catalog URL for a book or all books. Does not verify commit SHA.",
  { book: book.optional() },
  async ({ book }) => {
    const results = [];
    for (const b of books.filter((b) => !book || b.name === book)) {
      const url = b.deployedUrl;
      try {
        if (
          !/^https:\/\/(?:www\.)?(?:quadriviumpress\.com|quadriviumpress\.github\.io)\//i.test(
            url,
          )
        )
          throw Error("Unsupported catalog URL");
        const r = await fetch(url, {
          method: "HEAD",
          signal: AbortSignal.timeout(5000),
          redirect: "manual",
        });
        results.push({
          book: b.name,
          url,
          status: r.status,
          location: r.headers.get("location"),
        });
      } catch (e) {
        results.push({ book: b.name, url, error: e.message });
      }
    }
    return { results };
  },
);
await start();
