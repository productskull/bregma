# How Bregma looks, and how it stays that way

For whoever adds or changes something a person sees. The colours and the frame are in [SPEC.md](SPEC.md), section 9. The rules marked **T** have a test that fails when they are broken, most of them in `ui/src/test/source.test.ts`.

## 1. The feel

Calm, flat and square. One accent colour, chosen by the workspace, for what is current or chosen. Red only for what is overdue or wrong. Short words. What matters has weight, everything else is quiet.

## 2. Icons

1. **One set, one file:** `ui/src/components/Icon.tsx`. No SVG anywhere else (**T**), no icon library (**T**), no character such as a cross or an arrow in place of an icon (**T**).
2. **One colour.** An icon takes the colour of the text around it. It has none of its own (**T**).
3. **Every place in the menu has an icon.** The type `Place` in `ui/src/app/Frame.tsx` asks for it (**T**).
4. **An icon alone, or a word?**

| Use | For |
|---|---|
| Icon alone | What everybody knows: close, sync, filter, add, more, done, list, board |
| Icon and value | A choice that changes what is on screen, such as sort and group. The value stays visible |
| Word | Everything else. If the icon would have to be learned, it is a word: Prioritize, Save, Reset, Copy path |

5. **An icon alone always has a name,** shown on hover and keyboard focus and read aloud. Use `IconButton`, or `Popover` with `icon`. Both refuse to compile without one, and nothing else makes such a button (**T**). The name is drawn by `Tip`, once for the whole app and over everything else. A control only says `data-tip`; a label drawn inside a row or panel gets covered or cut off (**T**).
6. **One meaning, one icon.** Look in the set first. The same thing never gets a second icon or, elsewhere, a word: closing is always the cross, syncing always the two arrows (**T**).

**Drawing a new one.** On a grid of 24, with about 3 free on each side. One path, only lines, no areas. Straight lines and square corners, a curve only where the thing is round. It has to be clear at 18 px beside the others. Add it to `ICONS`, use it in the same commit: an icon nobody uses fails (**T**).

## 3. Weight

| What | How it looks | Why |
|---|---|---|
| Something you pick up, move or finish, such as a task | Lifted: `--border-strong` and `--shadow-card`, on hover `--shadow-raised`. Rows of a list share one lifted panel | It can be acted on |
| Something you read, such as a card on Home or an entry in the wiki | Flat: `--border`, no shadow | It rests |
| Something over the page: menus, dialogs, details | `--shadow-overlay` | It goes away again |

- Shadows come from these tokens, corners are square (**T**). The title is the strongest text on a card, the rest is small and muted.
- **Actions on a row or card** are a small toolbar: in the corner of a card, at the end of a row. It appears on hover and focus, is always there on touch, and never covers the title of a card. The most frequent action comes first, "More" last.

## 4. The side menu

Open it shows icon and name, collapsed only the icon with the name beside it on hover. The browser remembers which. A new place needs a short name, an icon and one line in `PLACES`. What sits beside the menu uses `--w-nav`, never a width of its own. Below 720 px it is a bar at the bottom with the icon above the name.

## 5. Tools of a workspace

A card of a tool looks right by itself. A page of its own uses the classes and variables of the app, and words on its buttons: icons are not handed to it. The skill `build-tool` tells the agent the same.

## 6. Before it is done

1. Does a part for it exist already? `ui/src/components/` first.
2. Look at it in light and dark, at 1280 and 375 px, with the menu open and collapsed.
3. Go through it with the keyboard only. Each icon says its name.
4. A new kind of control, a new weight or an exception to a rule here: show it to the owner first, then change this page in the same commit.
