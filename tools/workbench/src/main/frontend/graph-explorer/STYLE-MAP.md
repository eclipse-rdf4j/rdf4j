# Graph explorer style map

How the explorer's stylesheets (`graph-explorer.css` and component CSS imports, built to `styles/graph-explorer.css`) relate to the Workbench
design system (`src/main/frontend/static/styles/workbench-refresh.css`). `scripts/css-inventory.mjs --print` lists the
current class inventory; `src/test/frontend/graph-explorer/css-inventory.test.mjs` enforces the rules below.

## Rules

1. Every selector is scoped under `.graph-explorer` (the island root) or `html[data-theme="dark"] .graph-explorer`.
   The stylesheet stays linked after the user leaves the Graph page, so nothing may restyle Workbench elements.
2. No element-level rules (`*`, `html`, `body`, `button`, ...), no `@import`, no web fonts: the island inherits the
   Workbench typography (`--workbench-font`, `--workbench-code-font`, system stacks).
3. Controls are Workbench components, not look-alikes. A class name the TSX uses is either a `workbench-*` class
   (styled by the Workbench) or defined in an imported explorer stylesheet.
4. Rules for the explorer's chrome are rooted at `.graph-explorer #graph-explorer-app` (the island's `<main>`). The
   Workbench styles every `<button>`, `<p>`, heading and input on the page surface with element rules (for example
   `body.workbench-body .workbench-page-surface button`, specificity 0-2-2; `p:not(.workbench-field__help)`, 0-3-2),
   and those outranked plain `.graph-explorer .x` rules. Buttons that carry `workbench-action` classes are restyled
   only for the pressed state and a few compact sizes.
5. The explorer's short token names are aliases of Workbench tokens, so the light/dark switch and any future palette
   change of the Workbench apply to the explorer automatically:

   | explorer token | Workbench token |
   | --- | --- |
   | `--ink`, `--body`, `--muted` | `--workbench-ink`, `--workbench-body`, `--workbench-muted` |
   | `--canvas`, `--panel`, `--panel-strong`, `--selected` | `--workbench-canvas`, `--workbench-surface`, `--workbench-inset`, `--workbench-selected` |
   | `--line`, `--line-soft` | `--workbench-outline`, `--workbench-soft-rule` |
   | `--accent`, `--accent-strong`, `--on-accent` | `--workbench-primary`, `--workbench-primary-hover`, `--workbench-primary-text` |
   | `--coral`, `--coral-surface`, `--sand`, `--sand-surface`, `--success` | `--workbench-danger(-surface)`, `--workbench-warning(-surface)`, `--workbench-success` |
   | `--sans`, `--mono` | `--workbench-font`, `--workbench-code-font` |
   | `--radius`, `--control-radius`, `--control-height`, `--shadow` | `--workbench-radius`, `--workbench-control-radius`, `--workbench-control-height`, `--workbench-shadow` |

6. The graph palette is the explorer's own: `--graph-explorer-type-1..6-{stroke,fill}` (handed out to RDF types in the
   order they are first seen, so the first six types of a session never share a colour; untyped resources use the
   neutral loading colour), `--graph-explorer-literal-*`,
   `--graph-explorer-blank-*`, `--graph-explorer-loading-*`, with light values under `.graph-explorer` and dark values
   under `html[data-theme="dark"] .graph-explorer`. `GraphExplorerApp.tsx` references them as `var(...)` strings in
   SVG presentation attributes and inline styles, so the theme switch recolours nodes live. The node drop shadow
   (`feDropShadow`) takes `--graph-explorer-node-shadow(-opacity)`.

## Component map

| Explorer element | Workbench component |
| --- | --- |
| Page title | The Workbench page header; on a full-bleed page (`workbench-page-surface--full-bleed`) it is one compact row (32px icon tile, 20px title, description on the same line, hidden below 600px) — rules in `workbench-refresh.css`. |
| Shell (`#graph-explorer-app.app-shell`) | A Workbench card: surface, soft rule, radius, shadow, on the canvas-coloured island (16px bottom gutter). |
| Toolbar (`.graph-toolbar`) | One row at every width: `Add` (`workbench-action--primary`, `.add-to-graph`), `Query editor` (`workbench-action--secondary`), the View menu (named after the current view), history (`--ghost --icon`), Values / Labels / Filters (joined `--secondary` toggles), Layout and Tools menus, full screen (`--ghost --icon`). Icons come from `icons.tsx` (Workbench paths where the Workbench has the icon). |
| View tabs (`.primary-view-tabs`, `.view-menu`) | `workbench-segmented`: joined segments; the selected one has the selected fill and the 3px primary underline. |
| Pressed toggles, open menus | The same selected-segment look (`--selected` fill, 3px primary underline). |
| Menus (`.toolbar-menu-popover`, `.view-menu-popover`) | `workbench-popover` with `workbench-popover__option`-style rows (title + muted description, selected fill on hover); destructive rows in danger colour behind a rule. |
| Canvas overlays (selection bar, zoom, large-graph hint) | Small translucent cards (surface 94%, soft rule, overlay shadow). The selection bar is one row: the count, then Clear / Expand / Hide as `--secondary` buttons. |
| Details card (`.node-details`) | The selected node's card, floating at the top right of the canvas (a sheet along the bottom below 640px) so the graph never reflows: coloured type names, title, identifier with copy, Expand (`--primary`) / Explore / Pin / Hide, then a two-column list of values and of links (links are pill buttons with the linked node's type colour; `←` marks incoming links). |
| Find (`.graph-find`) | A Workbench search input on the canvas's top-left corner (translucent overlay card look, search icon inside); its matches are a `workbench-popover` listbox with label + muted type/IRI rows and the repository search last, in primary colour behind a soft rule. The selection bar sits below it. |
| "+N" badge (`.node-more`) | An 18px pill on a node's top-right corner: surface fill, the node's type colour as outline, 10.5px/700 muted count; primary fill on hover. |
| Statement card (`.statement-details`) | The details card for an edge: "Statement" kind line, predicate title, the subject → object pills, predicate IRI with copy and Explore, description, a two-column list (domain, range, usage), then "About this statement" with one bordered card per reifier / `rdf:Statement` / reference (kind in muted 11px, name, add button, its own two-column rows). |
| Statement buttons (`.node-details-statement`) | A quiet 22px icon button after each value and link in the details card, shown on hover and focus (always on touch); opens the statement card. |
| Statement links (`.statement-link`) | A dashed 1.2px line in the edge colour from a reifier or referrer to a small dot at the middle of the statement's edge; accent colour, 2px, when selected. |
| Chart series (`.chart-series`), more rows (`.table-more`) | The chart's property chooser as joined `--secondary` toggles (name + muted count); "Show N more" under a paged table as a `--secondary` button. |
| Moving canvas (`[data-moving]`, `[data-dragging]`, `.has-many-nodes`) | While the view moves or a node is dragged, node shadows and the overlays' backdrop blur are off (they cost 50 ms a frame); above 150 drawn nodes shadows are always off. |
| Empty state (`.empty-state`) | Centred title, one muted line, `--primary` "Load 100 statements", then `--secondary` "Add to graph" and "Open query editor". |
| Add to graph (`.add-dialog`) | A `workspace-library-dialog` hung below the top of the page (it grows downwards), with a 1rem heading, a pin (`--ghost --icon`, pressed = stays open after adding) and Close. It opens as one line (`data-room="line"`): a monospace field on the inset surface, as high as a control, with Add (`--primary`, the keys that add as a `kbd`: ⌘↵ or Ctrl+Enter, since Enter starts a new line) beside it. Under the field: suggestions (prefixes and earlier additions) as a listbox on the inset surface (`.add-dialog-suggestions`: label in ink, detail muted, the option under the arrow keys on a primary tint); one line under field and Add saying what adding the text will do (muted until something is typed, danger colour when it cannot be added); what the repository has for the name (`.add-dialog-preview`, muted while looking and when nothing is found); `--secondary` "Try “…”" buttons for a label nothing has; what the last addition did (`.add-dialog-done`, primary colour) while it stays open. For more than one resource, or once Enter starts a second line, it has grown (`data-room="grown"`: a field of three lines that grows with its text) and stays so until it is closed; then the action row is under the reading: "Choose a file…" (`--ghost`, left), Cancel (`--ghost`) and Add (right, kept together when the row wraps). No button asks for room or gives it back. A `workspace-library-error` with `--secondary` alternatives ("Go to line N" among them) shows when adding failed. Add adds what the repository has of RDF; where some of it is missing the dialog then asks about the rest, and the question has the dialog (`.add-dialog-rest`; the field is put away). The title says what was added ("Added 2 of 4 statements to the graph") on a band in the success colour with a round done mark (`.add-dialog-heading[data-done]`); where nothing could be added it stays "Add to graph". Under it: one line in ink ("The other 2 are not in the repository."); the statements on the inset surface (`.add-dialog-rest-view`: up to ten as subject, property, value in monospace, more than ten counted by property with a bar for each count); two switches in one bordered box (`.add-dialog-switches`: "Show them on the graph too", and indented under it "and upload them to <repository>", which cannot be ticked without the first). A ticked switch takes a tint (accent for the graph, danger for the repository) and says on its right what it adds ("Graph: +2", "Repository: +2"); nothing is said while nothing is ticked, and a switch that never can be ticked says why there, muted. Where the deployment has switched one of the two off there is one switch: the one that shows, or, not indented, "Upload them to <repository> and show them on the graph" ("Repository and graph: +2"). One button on the right says what it will do: "Leave them out" (`--primary`, focused; "Close" where nothing was added), "Show 2" (`--primary`), "Upload and show 2…" (`--danger`). The upload's second question keeps title and statements and puts "This changes the repository, not just the graph." over Back (`--ghost`, focused) and "Upload 2" (`--danger`). Up to 520px wide the buttons stack across the dialog, the one to press on top. Before any of that, RDF whose blank nodes have namesakes in the repository is asked about them in the same place (`.add-dialog-match`, blank-node-matches.tsx). The dialog is 720px wide while it asks (600px otherwise), for the two sides. A notice across the dialog asks (`.add-dialog-match-notice`: the Workbench's warning surface and warning colour, no border, the warning sign before the text). Under it a pair has a row between soft rules, with no box around them (`.add-dialog-match-table`): a small muted caption over each side ("In this text", "In <repository>") on the rule the rows start under, and over the ticks, where there is more than one pair, a tick with the caption "All" (`.add-dialog-match-all`) that answers for every pair on every page and shows a dash while some are ticked and some are not; the text's node on a chip in the notice's colours (`.add-dialog-match-chip--text`) with what it is under it in muted text (`.add-dialog-match-says`: its name or first value, or "address of ex:ada" where it has neither); the repository's node on a grey chip (`.add-dialog-match-chip`: monospace on the inset surface) with what it is beside it in ink (`.add-dialog-match-name`: said as the text's node is, what points at it included) and under them, muted, "3 of 3 statements already there" (body colour when all are); last, on the right, a tick labelled "Same node", unticked to begin with. A node without a namesake says "No blank node with this ID" and "New node", muted. The row that is compared takes a primary tint that runs into a gutter on each side and, when a click keeps it, an edge in the accent there; what the rows say stays in line with the notice. Fifty rows at a time: under them (`.add-dialog-match-pages`) "Show the other N" (`--ghost`, left, pressed while they are shown) and `--ghost` Previous and Next around "1–50 of N" (right). Then the two nodes side by side in bordered boxes (`.add-dialog-match-compare`, `.add-dialog-match-side`: a muted heading with the node on its chip, statements in monospace, the ones both have in ink behind an accent ✓), one under the other up to 520px; before a row is pointed at, one muted line says how. The foot is under a rule (`.add-dialog-match-foot`) and stays at the foot of the dialog when a low window makes it scroll: Skip (`--ghost`, focused) and Apply (`--primary`, disabled until a pair is ticked), on the right. Up to 520px the tick loses its words and the two buttons stack across the dialog. A file dragged over it gets the primary outline (`.is-dropping`). Up to 520px wide the line stacks: field, reading, Add across the dialog. Alignment: the field is as high as the buttons (`--add-control`: the control height, the touch height where the Workbench's buttons have it); the reading starts where the field starts and ends where Add ends; borderless buttons stand out of the edge by their inset, so that the cross of Close ends where Add ends and "Choose a file…" starts where the field starts. |
| Status bar (`.graph-footer`) | One 32px line: status, drawn graph size, and the type legend (type colour + name as quiet buttons that select the type; pressed = selected fill). Where something can be done about the status it follows the sentence: a 22px bordered text button (`.status-action`, "Remove them"), after a mark of how the canvas draws what it is about (`.status-mark--local`: a small dashed box in the warning colour). |
| Not in the repository (`.is-local`) | Statements that "Add to graph" shows from pasted RDF without uploading them: the link is dashed (6 4) in the warning colour with an arrowhead of that colour (`#arrow-local`), and so is the outline of a node that only such statements hold. Active, selected and path states keep their accent colour over the dashes. The dot view draws the links dashed and a dashed ring round each such node (`--graph-explorer-canvas-local`), quieter when there are hundreds. Pointed at, both say "Not in the repository". In Load history such a load has the warning dot, "not in the repository" in its line, and "Remove from the graph" (`--ghost`) in its details. |
| Side panels (filters, paths and groups, load history) | 300px panels with a header (15px title, muted count) and a `--ghost --icon` close button; inputs and checkboxes are the Workbench's. |
| Filter panel (`#graph-filter-sidebar`) | Header with the match count and Clear all; active filters as removable chips (selected fill, primary-tinted border) grouped per filter, with a muted "or" or a primary "and" between the values of a filter and a thin line between filters; a search field; one disclosure per filter whose closed summary previews its values (or its min – max), a "Match: Any value / All values" pair of pill choices (selected fill, primary border) above the values of type and property filters, with "N · all" in the closed filter's badge; checkbox rows with a count bar in the value's colour, from–to inputs for numbers and dates; "N more filters" as a quiet primary text button. |
| Data views | Sticky one-row header (title, count, actions); the triple table follows `table.data` (inset header row, soft rules); entity cards are Workbench cards with a type-coloured top rule. |
| Node actions (`.predicate-menu`) | A `workbench-popover` at the pointer (a bottom sheet below 640px): the node's name, then rows like `workbench-popover__option` (Expand, Details, Expand by relation ▾, selection actions, Hide in danger colour), groups separated by soft rules. |
| Query drawer | Workbench fields (`workbench-field`, 12px/600 labels, Workbench inputs), `--primary` Run query, bordered disclosures for the filter query and the label, language and graph settings; "?" help buttons open in the flow (help-tip.tsx). |

## Layout

The island root (`.graph-explorer`) is sized by `main.tsx` to the viewport height below its own top edge
(`--graph-explorer-height: calc(100dvh - <top>px)`, measured again on window resize and whenever the elements above
it change size), keeps a 16px bottom gutter, and the Graph page's `#workbench-page-surface` gets
`workbench-page-surface--full-bleed` (no width cap, padding or card chrome) while the island is mounted. The page never
scrolls: on `#workbench-app[data-workbench-view="graph"]` the Workbench footer is hidden and the document's vertical
overflow is clipped (rules in `workbench-refresh.css`, which apply before the island loads).

## Responsive layout

The island (`container-name: graph-explorer`) and the graph panel (`container-name: graph-panel`) are size
containers, so the explorer reacts to its own width beside the Workbench sidebar and beside an open query drawer:

- graph panel ≤ 1040px: toolbar buttons show only their icons (names stay in `aria-label` and `title`);
- graph panel ≤ 820px: the menu chevrons and the layout state in the status bar are hidden, side panels overlay the canvas;
- graph panel ≤ 640px: menus open as bottom sheets; once the icons no longer fit, the compact toolbar moves history, Values and Labels into Tools; the status bar shows only the status;
- island ≤ 900px: the query drawer overlays the graph; island ≤ 640px: node actions open as a bottom sheet.

Touch devices and windows ≤ 900px get the Workbench's 44px control height. `prefers-reduced-motion` stays a media query.

## Large-graph canvas

`graph-canvas-controller.ts` reads `--graph-explorer-canvas-*` (edge, node, label plate, group, community, labels, selection)
from the island at draw time and passes the edge and node colours into the WebGL layer, so the dot renderer (shown
below 5 % zoom, below 20 % for more than 900 drawn nodes, and for graphs above 2,000 drawn nodes) follows the theme too; the WebGL edge layer under the cards
of graphs from 180 nodes reads the same edge and node tokens. A community is a region in `--graph-explorer-canvas-community`
(fill, one tint for all: the dots keep the colours of their types) with a 1px
`--graph-explorer-canvas-community-outline` 14px outside its outermost dots, 2px while pointed at, and its name in
`--graph-explorer-canvas-community-label` (600 13px) above it. A link between two communities is drawn at 30 % of the
strength of a link inside one. Behind cards the same region is `.community-region` in the SVG: the same fill and
outline 28 graph units outside the cards, its name at 13 screen pixels whatever the zoom.
