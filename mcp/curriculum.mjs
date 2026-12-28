import { z } from "zod";
import { resolve, dirname, join } from "node:path";
import {
  root,
  baton,
  books,
  book,
  catalog,
  documents,
  inside,
  create,
} from "./common.mjs";

const { tool, start } = create("curriculum");
const sims = catalog(baton, "simulation");
const simulation = z.enum(sims.map((s) => s.name));
function index(name) {
  const references = [],
    missingBooks = [];
  for (const b of books.filter((b) => !name || b.name === name)) {
    if (!inside(root, b.name)) {
      missingBooks.push(b.name);
      continue;
    }
    for (const { file, text } of documents(b.name)) {
      if (!text.includes("openlyceum")) continue;
      const lines = text.split(/\r?\n/);
      lines.forEach((line, i) => {
        const m = line.match(
          /^\s*[`:]{3,}(?:\{openlyceum\}\s+|\{simulation\}\s+openlyceum:)([\w.-]+)/,
        );
        if (!m) return;
        const sim = sims.find((s) => s.name === m[1]);
        const options = {};
        for (const l of lines.slice(i + 1, i + 30)) {
          const pair = l.match(/^\s*:([\w-]+):\s*(.*)$/);
          if (!pair) break;
          options[pair[1]] = pair[2].trim();
        }
        const issues = [];
        if (!sim) issues.push("Unknown or nonpublic catalog entry");
        const screens = options.screens?.split(",").map(Number) ?? [];
        const initial =
          options.screen === undefined ? undefined : Number(options.screen);
        const selected = [
          ...new Set([...screens, ...(initial === undefined ? [] : [initial])]),
        ];
        if (
          sim &&
          selected.some(
            (n) => !Number.isInteger(n) || n < 1 || n > sim.screens.length,
          )
        )
          issues.push("Screen outside catalog range");
        if (
          initial !== undefined &&
          screens.length &&
          !screens.includes(initial)
        )
          issues.push("Initial screen outside selection");
        const placeholder = options.placeholder;
        let fallback = "disabled";
        if (!("no-placeholder" in options)) {
          if (!placeholder) {
            fallback = "Baton screenshot";
            if (sim && !inside(baton, "screenshots/" + sim.name + ".png"))
              issues.push("Default screenshot missing locally");
          } else if (/^https?:/i.test(placeholder))
            fallback = "remote (unchecked)";
          else {
            fallback = "local";
            const rel = placeholder.startsWith("/")
              ? placeholder
              : join(dirname(file), placeholder);
            if (!inside(resolve(root, b.name), rel))
              issues.push("Missing local placeholder");
          }
        }
        references.push({
          book: b.name,
          file,
          line: i + 1,
          simulation: sim?.name ?? null,
          screens,
          initial,
          placeholder,
          fallback,
          customAlt: Boolean(options.alt),
          label: options.label,
          issues,
        });
      });
    }
  }
  return { references, missingBooks };
}
tool(
  "find_simulation_uses",
  "Locate OpenLyceum directives by book, simulation or one-based screen. Includes embeds without a screen restriction.",
  {
    book: book.optional(),
    simulation: simulation.optional(),
    screen: z.number().int().positive().optional(),
  },
  ({ book, simulation, screen }) => {
    const { references, missingBooks } = index(book);
    return {
      missingBooks,
      references: references.filter(
        (r) =>
          (!simulation || simulation === r.simulation) &&
          (!screen || !r.screens.length || r.screens.includes(screen)),
      ),
    };
  },
);
tool(
  "audit_embeds",
  "Flag missing placeholders, unknown simulations and screen mismatches.",
  { book: book.optional() },
  ({ book }) => {
    const { references, missingBooks } = index(book);
    return {
      missingBooks,
      checked: references.length,
      findings: references.filter((r) => r.issues.length),
    };
  },
);
tool(
  "simulation_coverage",
  "Count directives and distinct books for each public simulation.",
  { unusedOnly: z.boolean().default(false) },
  ({ unusedOnly }) => {
    const { references, missingBooks } = index();
    return {
      missingBooks,
      coverage: sims
        .map(({ name }) => {
          const matches = references.filter((r) => r.simulation === name);
          return {
            name,
            count: matches.length,
            books: [...new Set(matches.map((r) => r.book))],
          };
        })
        .filter((r) => !unusedOnly || !r.count),
    };
  },
);
tool(
  "suggest_simulations",
  "Rank public simulations by exact catalog topic matches in chapter headings and report existing embeds.",
  { book, chapter: z.string().min(2).max(150) },
  ({ book, chapter }) => {
    const matches = documents(book).filter((d) =>
      d.file.toLowerCase().includes(chapter.toLowerCase()),
    );
    if (matches.length !== 1)
      throw Error(
        "Specify a unique chapter path. Matches: " +
          matches
            .slice(0, 10)
            .map((d) => d.file)
            .join(", "),
      );
    const { file, text } = matches[0];
    const headings = text
      .split("\n")
      .filter((l) => /^#+ /.test(l))
      .join(" ")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, " ");
    return {
      file,
      suggestions: sims
        .map((s) => ({
          name: s.name,
          alreadyEmbedded: text.includes("{openlyceum} " + s.name),
          topics: s.physicsTopics.filter((t) =>
            (" " + headings + " ").includes(
              " " + t.toLowerCase().replaceAll("-", " ") + " ",
            ),
          ),
        }))
        .filter((s) => s.topics.length)
        .sort((a, b) => b.topics.length - a.topics.length)
        .slice(0, 12),
    };
  },
);
await start();
