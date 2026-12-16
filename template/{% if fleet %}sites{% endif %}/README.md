# Sites

One folder per site, named by its slug: `sites/<slug>/` holds `site.toml`, the pages, the content
and the public files of that site alone. A new site starts as a copy of `core/templates/site/`;
the tool that creates it writes its `site.toml` (see `core/templates/site/site.toml.example`).
A site can stay on an older core while the others move on, if that core is tagged `core-vX.Y.Z`
(`pnpm core:tag`): its `core` then names that version. `pnpm export:site <slug> <folder>` takes a
site out of the fleet, with the core it uses.
