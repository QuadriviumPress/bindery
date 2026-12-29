import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";
import assert from "node:assert/strict";
import test from "node:test";
import { resolve } from "node:path";
const book = "modernPhysics";
const suites = {
  bindery: {
    list_books: {},
    check_myst_drift: { book },
    check_book_compliance: { book },
    find_broken_references: { book },
    validate_figures: { book },
    inspect_exports: { book },
    check_deployments: { book },
  },
  curriculum: {
    find_simulation_uses: { simulation: "DiffractionLab" },
    audit_embeds: {},
    simulation_coverage: {},
    suggest_simulations: { book, chapter: "ch-05-diffraction" },
  },
};
for (const [server, cases] of Object.entries(suites))
  test(server, async (t) => {
    const client = new Client({ name: "smoke", version: "1" });
    await client.connect(
      new StdioClientTransport({
        command: process.execPath,
        args: [resolve(import.meta.dirname, server + ".mjs")],
        // By default the transport drops variables such as OPENLYCEUM_ROOT.
        env: process.env,
      }),
    );
    try {
      const { tools } = await client.listTools();
      assert.deepEqual(
        tools.map((x) => x.name).sort(),
        Object.keys(cases).sort(),
      );
      for (const [name, args] of Object.entries(cases))
        await t.test(name, async () => {
          const res = await client.callTool({ name, arguments: args });
          assert.ok(!res.isError, res.content[0]?.text);
          const data = res.structuredContent;
          assert.ok(data);
          if ("exitCode" in data) assert.ok([0, 1].includes(data.exitCode));
          if (data.references)
            assert.ok(
              data.references.some((r) => r.simulation === "DiffractionLab"),
            );
          if (data.coverage) assert.ok(data.coverage.length > 0);
          if (data.issues)
            assert.ok(data.issues.every((i) => !i.file.startsWith("tests/")));
          if (name === "audit_embeds") assert.ok(data.checked > 0);
          if (name === "check_deployments")
            assert.equal(data.results[0].book, "modernPhysics");
        });
      const bad = {
        name: server === "bindery" ? "validate_figures" : "audit_embeds",
        arguments: { book: "../" },
      };
      assert.equal((await client.callTool(bad)).isError, true);
    } finally {
      await client.close();
    }
  });
