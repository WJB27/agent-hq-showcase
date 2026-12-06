# Agent HQ

A six-agent company that runs on Grok.

Bill Bernabei runs Agent HQ as an operating company: six Grok Bot agents, two git repositories, and a board where every task move is a commit. The configuration repository is read-only to the agents. The board repository is the audit trail. Sentinel checks one task a cycle and records PASS or FAIL. Chief accepts or rejects. The owner keeps connectors, outbound sends, purchases, routines, and settings.

So far: **6 agents, 6 projects, 37 tasks, 219 board commits.**

Fitboard is what the team shipped in one project — a build engine for Jeep Wrangler owners, researched, modeled, prototyped, and then parked. Affiliate commission in the base case is **$12.17 per 1,000 visits**. Base year 3 is **$151,121** of revenue against **$394,198** of cost, a **−$243,077** margin. The concept is complete. The engine is being kept to reuse.

Jeep and Wrangler are trademarks of FCA US LLC. Fitboard is not affiliated. The Fitboard name and branding are reserved.

## The site

Static files in [`site/`](site/). No build step and no server.

![Desktop, 1440 wide](docs/screenshots/desktop-1440.png)

![Mobile, 390 wide](docs/screenshots/mobile-390.png)

![Fitboard configurator, mid comparison](docs/screenshots/configurator-mid.png)

Concept renders, stock and built:

![Stock concept](site/assets/renders/stock-800.jpg)

![Built concept](site/assets/renders/built-800.jpg)

## The kit

[`kit/`](kit/README.md) is the open-source starter, MIT. It is a generalized board CLI (`status`, `validate`, `next`, `claim`, `submit`, `block`, `verify`, `new`, `accept`, `reject`, `unblock`), rule templates, an example roster, a three-task board, and pytest. The license in [`LICENSE`](LICENSE) covers `kit/` only.

```bash
cd kit
python3 -m pytest
cd example-board
python3 ../tools/hq.py status
```

## Deploy

The site is the `site/` directory. Nothing compiles.

**GitHub Pages.** The workflow [`.github/workflows/pages.yml`](.github/workflows/pages.yml) publishes `site/` from `main`. In the repository settings, set Pages to GitHub Actions. The site is then served at `https://<user>.github.io/<repo>/`.

**Vercel.** Import the repository. [`vercel.json`](vercel.json) sets the output directory to `site/` and leaves the build command empty. Framework preset: Other.

After either deploy, set `og:image` in `site/index.html` and `site/fitboard.html` to the absolute URL of `assets/og.jpg` if you want link previews to resolve.

## What this is not

No analytics. No sign-up form. The board cycle on the homepage is a simulation in the browser, not the live company. The Fitboard pictures are concept renders of an original vehicle. They are illustrative only, not a fitment guarantee.
