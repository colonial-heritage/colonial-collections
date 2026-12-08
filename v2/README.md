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
| `styles.css` | Our own stylesheet. The datahub loads it after its own, so these rules win: headings, links and letters set as in the first version. | written from `apps/researcher/src/app/globals.css` |
| `parts/` | Our own versions of parts of a page; see below. | see below |
| `build-rules.cjs` | Our own rule for the build: a `.yaml` file is read as text. The video lists need it. | the same rule in `apps/researcher/next.config.mjs` |
| `branding/` | The logos, the icon beside the logo, the drawing in the footer and the browser icon. | `packages/ui/branding`, `apps/researcher/src/app` |
| `datahub-version` | The one version of p-322/datahub this site is built against. | new |

Until the move is complete, the first version keeps reading its own files in
`apps/` and `packages/`. A change made there does not reach this folder, and
the other way round.

## Our own versions of parts

The datahub has one design, and lets a customer replace certain parts of a
page with a version of its own. We replace two, so that they look as they did
in the first version. Both are copies of the first version's files; they do
not read anything outside this folder and the datahub.

| File | What it is | Copied from |
| --- | --- | --- |
| `parts/home-page.tsx` | The whole home page. | `apps/researcher/src/app/[locale]/(home)/page.tsx` |
| `parts/community-card.tsx` | The box that shows one community in a list. | `apps/researcher/src/app/[locale]/communities/community-card.tsx` |
| `parts/own-files/search-field.tsx` | The search field on the home page. | `packages/ui/list/search-field.tsx` |
| `parts/own-files/background.tsx` | The line drawing behind the title. | `packages/ui/branding/background.tsx` |
| `parts/own-files/walkthrough/` | The video tutorials on the home page: the titles, and the video beside them. | `apps/researcher/src/components/walkthrough/` |
| `parts/own-files/walkthrough/en.yaml`, `nl.yaml` | The list of videos, per language. Change a title, a text or a video here. | `apps/researcher/src/messages/*/walkthrough.yaml` |

The colours these files name (`consortium-blue-800` and the like) are the
first version's palette, kept under the same names in `theme/theme.json`.

A part we replace does not get the datahub's later changes to that part.
When the datahub changes underneath one of these files, the build of this
folder says so at the moment `datahub-version` is moved.

## For now

- The site signs nanopublications as Sawubona Commons, on the test registry.
  Colonial Collections gets an identity of its own before it goes live.
- The home page and the community boxes are the first version's. Every other
  page has the datahub's own design, in our colours.
- The dataset browser and the research aids are not part of this folder yet.
