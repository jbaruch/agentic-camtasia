# Independent theme duplication

This non-executable historical workflow was exercised in the English UI of Camtasia Mac 2026.2.4,
project format `10.0`, with `.tsctheme` version `0.0.1`. It preserves the source
theme's identity and gives the copy an independent logo resource. It uses Theme
Manager; no theme-duplication CLI or complete official theme schema is asserted.
The [theme reference](advanced-features.md#themes) owns application, package,
missing-theme and preexisting-file normalization contracts.

## Local file copy

Copy the source `.tsctheme` to a new path and replace the copy's top-level
`id` with a new UUID (for example, from `uuidgen`). Edit the copy's color
and font resources as needed. Apply the copy by path with
[`quick_properties.py apply-theme`](quick-properties.md#theme-slots-and-application).
This workflow requires no Theme Manager registration. The theme file copy
retains its existing media references. Logo replacement follows the separate
[media contract](media-quick-properties.md#logo-mapping-application-and-images).

## UUID and label behavior

In both the Default and an owned custom-theme probe, **Duplicate** produced a
new UUID with the source's previous English label. The UUID that existed before
duplication received the entered label. This occurred with both accessibility
value entry and typed text. Selecting a label alone can therefore target the
source UUID. Read the definition's `id` and UUID-named file after each operation.

The verified sequence uses a temporary label, then two native renames:

| Definition | Before Duplicate | After Duplicate | After both renames |
| --- | --- | --- | --- |
| Original UUID A | Source | Temporary | Source |
| New UUID B | Absent | Source | Copy |

The original theme's logo path stays on A. B receives a native copy in another
resource directory, retaining the filename and initial bytes. The observed
files have different inodes, not merely different path strings. The new
definition initially has an `en-US` name; a native save materializes the empty
locale entry. The source's locale labels survive the restoration sequence.
Other editor builds and UI locales need their own identity readback.

## Historical sequence

The test captured the source definition and logo, then used the Theme Manager
gear menu's **Duplicate** command with a temporary label. It renamed UUID B to
the copy label and restored UUID A's original label. Duplicate and Rename
wrote files before Theme Manager Save. The test checked source bytes and
copy identity before editing the copy's colors, fonts and logo. A and B were
applied to separate controls with explicit mappings. Saved theme IDs,
concrete values, logo source references and renders established the result.

For binding shapes and theme coverage, use the
[text/color contracts](quick-properties.md) and
[media Logo contract](media-quick-properties.md#logo-mapping-application-and-images).
Do not infer ownership from a displayed name, the preview callout, or matching
logo basenames.

## Native verification

The owned source has four colors, one font and one synthetic PNG logo. After
the rename sequence, its bytes are identical to its pre-duplication native save.
The copy differs only at UUID, English label and logo path; all other definition
values, resource descriptors and tags remain equal. Two separate logo paths
and inodes initially contain identical bytes.

Native edits change only the copy's Accent 1 from `#FF739922` to `#FFE05020`
and Font 1 from Montserrat to Arial. The source definition stays byte-identical.
After normal Quit, a controlled change to the copy's PNG changes that resource
alone; the source PNG remains unchanged. This file-level logo edit is distinct
from the native color/font edits.

Two four-second Groups apply the source and edited copy in one eight-second
project. Each retains its own theme UUID. Native application writes the mapped
fill and rich font override, while the Callout's default font remains intact.
It imports each logo into a separate bundled source with matching bytes. The
copy's cyan logo and orange/Arial treatment remain distinct from the source's
quadrant logo and green/Montserrat treatment.

After normal Quit, both owned definitions and their installed logo resources
are removed and the preexisting user theme inventory/bytes are restored. A fresh
process reopens and saves the project with both theme files absent. Its complete
payload remains equal except the command counter; the selector shows
**Select Theme...** while retaining the saved UUIDs and concrete styling.

Two native MP4s have identical complete decoded video and audio. All four
sampled frames show the expected independent color, typography and logo states;
eight both-channel audio windows retain the background source tone. All three
bundled source hashes remain unchanged. Structural and exact-build schema checks
pass; the two raw Callout-metadata omissions remain separately reported under
the existing profile correction. Physical font-file identity, cross-host font
availability and deletion behavior for copied/shared resources remain outside
this probe. Completed disposable projects, movies, images and diagnostics are
deleted after these findings are incorporated.
