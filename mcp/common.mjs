import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { readFileSync, existsSync, realpathSync } from "node:fs";
import { resolve, sep } from "node:path";
import { execFileSync } from "node:child_process";
import { z } from "zod";

export const root = resolve(import.meta.dirname, "../..");
export const baton = resolve(
  process.env.OPENLYCEUM_ROOT || resolve(root, "../OpenLyceum"),
  "Baton",
);
export function catalog(folder, type) {
  return JSON.parse(
    readFileSync(resolve(folder, "structure/repos.json")),
  ).repos.filter(
    (r) =>
      r.type === type &&
      r.status === "active" &&
      !r.private &&
      /^[a-zA-Z0-9][\w.-]*$/.test(r.name),
  );
}
export const books = catalog(resolve(root, "bindery"), "book");
export const book = z.enum(books.map((b) => b.name));
export function inside(dir, file) {
  const path = resolve(dir, file.replace(/^\/+/, ""));
  return (
    path.startsWith(dir + sep) &&
    existsSync(path) &&
    realpathSync(path).startsWith(dir + sep)
  );
}
export function documents(name) {
  if (!inside(root, name)) throw Error("Missing checkout: " + name);
  const cwd = resolve(root, name);
  const files = execFileSync(
    "git",
    [
      "ls-files",
      "-z",
      "--cached",
      "--others",
      "--exclude-standard",
      "--",
      "*.md",
    ],
    { cwd, encoding: "utf8", maxBuffer: 8e6 },
  );
  return files
    .split("\0")
    .filter(
      (f) =>
        f &&
        !/(^|\/)(README\.md|tests?|h5p|node_modules|_build|\.github|scripts|plugins|doc|docs\/development)(\/|$)/i.test(
          f,
        ) &&
        inside(cwd, f),
    )
    .map((file) => ({ file, text: readFileSync(resolve(cwd, file), "utf8") }));
}
export function create(name) {
  const server = new McpServer({ name, version: "1.0.0" });
  function tool(id, description, inputSchema, fn) {
    server.registerTool(
      id,
      { description, inputSchema, annotations: { readOnlyHint: true } },
      async (args) => {
        const data = await fn(args);
        return {
          content: [{ type: "text", text: JSON.stringify(data) }],
          structuredContent: data,
        };
      },
    );
  }
  return { tool, start: () => server.connect(new StdioServerTransport()) };
}
