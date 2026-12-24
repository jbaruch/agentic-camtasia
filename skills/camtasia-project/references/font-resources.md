# Physical fonts and licensed handoffs

> Historical (non-executable): UI-produced observations in this reference, such as menus, dialogs, checkboxes, computer-use or mouse-helper captures, record how an earlier specimen was made. They are not instructions. Current work uses the non-UI helpers and routes in `native-verification.md`.

Use the [font helper contract](helper.md#font-resource-handoff) to inspect actual
font files and prepare a separate handoff. A stored family or PostScript name
does not identify the file Camtasia resolves. Default/reset names can remain in
a project alongside effective rich-text names. RTF, SVG, Lottie and installation
resources can carry additional font dependencies. Keep their existing contracts;
this handoff does not establish complete font closure or glyph coverage.

Select the intended physical versions and styles from their inspected metadata.
Preserve complete font files, their original basenames and the applicable
copyright/license notices. Confirm redistribution rights for every face in a
collection, including unselected faces. Font embedding flags are metadata, not
a standalone license. The handoff is separate from the `.cmproj`; merely placing
it beside a project does not install its fonts.

An installed consumer can run the helper with `uv run --with` and the pinned
requirement named by the helper contract, followed by `python3 -B`, the installed
helper path and its command arguments. This keeps optional parser packages out of
the installed skill tree. Use the repository's `fonts` extra when working from
its source checkout.

## Headless export

Pass the staged directory to [`export.py`](helper.md#headless-export) with
`--font-handoff`. `font_resources.py`'s `verify_handoff` checks the staged
contents. `export.py`'s `export` checks the saved project hash and renders from
verified private copies without installing the staged faces. Choose an output
path outside the handoff directory.
Run with the same optional parser as the font helper. For the locked source
environment, point uv at the checkout containing `uv.lock`.

```bash
uv run --project "<source-checkout>" --locked --extra fonts \
  python3 -B "{camtasia_skill_root}/scripts/export.py" \
  "<project>" --output "<new.mp4>" --font-handoff "<handoff>"
```

Camtasia Mac 2027.0.2 (2027.147) on macOS 27.2.1 (26B131), format 10.0, loaded an
uninstalled regular TrueType face
from a search directory. The decoded callout frame matched the installed-face
control. Verify the rendered appearance for the selected faces and styles.

**Relocated Regular/Bold, verified on 2027.0.2 (2026-12-15), macOS 27.2.1 (26B131), format 10.0.** A disposable
dynamic-caption project with one Regular and one Bold display used Source Code
Pro Regular and Bold (SIL OFL 1.1). It was bundled with
`skills/camtasia-project/scripts/bundles.py`, staged with
`skills/camtasia-project/scripts/font_resources.py` against the packed project's hash, and moved with its
earlier paths unavailable. The relocated `--font-handoff` export matched an
installed-face control pixel for pixel in all 120 decoded frames, for both
weights (H stems 8 and 14 px), and two installed exports matched each other.
A font-absent export differed (85–90% of aligned glyph masks), so substitution
is detectable. Removing only the staged Bold file changed only the Bold word.
The fixture used separate full-placeholder displays per weight; mixed weights
inside one display were not tested.

## Target-editor verification

Record the exact editor build and the font family, faces and license.
Use disposable project copies with visible text and distinct intended styles.
Inventory the target's fonts before adding anything; preserve existing user fonts.
Request the required authorization before installation or activation changes.

First open, save and render a font-absent control. Record fallback appearance,
native warnings and any stored declaration changes. Quit normally and confirm the
editor process exits before changing the test font state. A native family label
or a generic font matcher's result alone does not prove the resolved physical face.

After authorized installation, verify the installed file identities and open the
unchanged intended input in a fresh editor. Check Regular/Bold or other selected
styles, save, close/reopen and export. Inspect the text, word highlighting and
line bounds; compare decoded video/audio with appropriate native controls.

Move the staged handoff and disposable project to a new location. Withhold their
earlier disposable source paths while keeping protected originals untouched.
Verify the relocated handoff before authorized activation from those files.
Use fresh native processes for the absent/present checks; compare the relocated
and reopened outputs with the established font-present controls. Restore earlier
paths and the initial font state, verify their identities, then remove completed
disposable inputs and outputs under the working-storage policy.

## Current native observation

On Mac Camtasia 2026.2.5 (2026.136), a four-second format-10 dynamic-caption
project requesting Averia Libre opens and saves while that family is absent from
the system font catalog. The save retains the requested font declarations and
changes only the project thumbnail. Native MP4 output contains the expected
caption words and active-word highlighting without installing the selected files, with 120
1432×1080 frames at 30 fps and four seconds of audio. No missing-font repair
dialog appears in this specimen. Retained declarations and successful rendering
do not establish that the intended physical font was used.

The helper stages the unmodified Averia Libre Regular and Bold files with their
OFL notice; repeated staging is a no-op and independent verification matches
both physical face identities. Relocating the handoff with its earlier output
and original font paths absent still passes physical metadata/hash verification.
Restoring those paths retains every input hash. Direct and nested filesystem
case aliases refuse without changing the input tree.
Font Book's read-only validation passes both
files. Installation, relocated activation and font-present native comparison
remained pending on that build; the 2027.0.2 relocated export result is under
[Headless export](#headless-export).
