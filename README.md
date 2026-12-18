# ResearchGraph

ResearchGraph turns a set of research papers into a comparison table and knowledge graph
in which every extracted claim links back to the page and sentence it came from.
It is for students and researchers doing literature reviews, starting with computer science and ML.

**Status:** early setup (Phase 0). Only the base of the web app exists so far.

## Run the web app

You need Node.js 22 and pnpm 9.

```bash
pnpm install
pnpm dev
```

Then open http://localhost:3000. These pages exist only while developing:

- http://localhost:3000/dev/theme: theme colours and fonts
- http://localhost:3000/dev/shell: the project page layout
- http://localhost:3000/dev/states: loading, empty and error states

## Documents

- [CLAUDE.md](CLAUDE.md): project brief, scope and tech stack
- [docs/PLAN.md](docs/PLAN.md): plan for the current phase
- [docs/DECISIONS.md](docs/DECISIONS.md): important decisions and the reasons for them

## Configuration

Copy `.env.example` to `.env` and fill in the values. Never commit `.env`.
