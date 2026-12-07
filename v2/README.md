# Colonial Collections on the datahub's second version

This folder is everything of Colonial Collections that the new datahub needs.
The application itself is [p-322/datahub](https://github.com/p-322/datahub),
which holds nothing of any one customer and is built against a folder like
this one. Nothing here depends on the rest of this repository: once the move
to the second version is complete, the other folders can go and this one
keeps working.

| File | What it holds | Copied from |
| --- | --- | --- |
| `settings.json` | The site's name and address, how its nanopublications are signed, the logo, the links in the header and the footer. | new |
| `theme/theme.json` | Colours, font names, shadows. | the palette in `packages/tailwind-config` |
| `texts/en.json`, `texts/nl.json` | The interface texts, in Colonial Collections' wording. | `apps/researcher/src/messages/*/messages.json` |
| `pages/en/`, `pages/nl/` | The about, FAQ, contact and roadmap pages. | `apps/researcher/src/messages/*/about.mdx`, `packages/content` |
| `walkthrough/en.yaml`, `walkthrough/nl.yaml` | The video tutorials on the home page. | `apps/researcher/src/messages/*/walkthrough.yaml` |
| `pages/*/home.mdx` | The block on the home page: the same video tutorials, as a page the new datahub shows. | written from the walkthrough files |
| `branding/` | The logos and the browser icon. | `packages/ui/branding`, `apps/researcher/src/app` |
| `datahub-version` | The one version of p-322/datahub this site is built against. | new |

Until the move is complete, the first version keeps reading its own files in
`apps/` and `packages/`. A change made there does not reach this folder, and
the other way round.

## For now

- The site signs nanopublications as Sawubona Commons, on the test registry.
  Colonial Collections gets an identity of its own before it goes live.
- The colours in `theme/theme.json` are a first mapping of the palette onto
  the new datahub's colour names, to be judged on the staging site.
- The dataset browser and the research aids are not part of this folder yet.
