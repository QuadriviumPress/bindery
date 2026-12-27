---
name: quadrivium-myst-presentation
description: How QuadriviumPress MyST chapters present exercises, callouts, and labels. Read before adding a problem, worked example, figure, or admonition. The starter copy is opiniatedMystmdBookTemplate.
---

# MyST presentation

New chapter prose follows this contract. The sample pages in
`opiniatedMystmdBookTemplate` (`chapters/ch-01-getting-started.md` and
`chapters/ch-02-interactive-content.md`) are the copy to imitate. Simulation
embeds and tab sets stay in
[`quadrivium-myst-directives`](../quadrivium-myst-directives/SKILL.md).

Use backtick fences. New books use `chapters/ch-NN-slug.md`; in an existing
book, follow its established content paths and numbering.

## Callouts

| Directive | Role |
| --- | --- |
| `{note}` | Learning objectives and pointers to external resources |
| `{important}` | Laws, principles, and key equations |
| `{tip}` | Strategy and shortcuts |
| `{warning}` | Common mistakes and sign or unit pitfalls |

```{note}
State what the reader should be able to do after the chapter.
```

## Labels

- Equations: `eq:` prefix, then a chapter token and a name, as `eq:starter:energy`
- Figures: `fig:` prefix, the same way, as `fig:starter:logo`
- Exercises: `ex:` prefix, as `ex:starter:energy`
- Solutions: `sol:` prefix, as `sol:starter:energy`

Cross-reference equations with `{eq}` and figures with `{ref}`. Give every
figure alternative text.

## Exercises

Problems are `{exercise}` directives. Hide the worked answer in a `{solution}`
dropdown bound to that exercise label.

```{exercise}
:label: ex:starter:energy

A system emits a photon. Which quantity in {eq}`eq:starter:energy` sets the
energy scale?
```

```{solution} ex:starter:energy
:label: sol:starter:energy
:class: dropdown

The energy is proportional to the square of the speed of light.
```

A converted textbook may keep the source's problem markup when changing it
would rewrite the source's pedagogy. That exception belongs in the book's
`AGENTS.md` under **Presentation gap**, not in a one-off directive invented
for a single chapter.

## Predictions and comparisons

Ask students to predict a specific outcome in a `{card}` with the class
`qp-prediction`. State which variables stay fixed. Put the evidence below it.
For paired diagrams, place a responsive `{grid}` inside a single labeled
`{figure}`. Give each panel meaningful alt text and use the shared caption
to explain scale, units and normalization. Follow the comparison with a
short transfer problem and a labeled dropdown solution. See the starter's
second chapter and Modern Physics Lab experiment 5. Check the narrow layout
and any print editions. Keep assessed answers outside student builds.

For standalone chapter PDFs, use a unique export ID for each chapter and
reference it from that page's `downloads`. MyST resolves IDs across the book.
Check the filename on at least two different chapter pages and verify that
unavailable downloads disappear in a build without exports.
