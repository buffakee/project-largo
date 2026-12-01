# Native theme previews — Beta 2

Selecting a theme now previews it before **Apply palette**. The picker shows
the theme list and a preview pane side by side, or vertically on a narrower
window. Choose **GTK4 / libadwaita** or **Qt6 Widgets** to inspect the native
samples. The enlarge button opens the selected sample at a more readable size.
The surrounding Largo interface retains the applied appearance.

This functionality is included in Beta 2. Earlier Beta 1 Hotfix 2 downloads do
not gain it automatically; install the new release to use it.

## What is shown

- Native widget samples with navigation, text input, checked and disabled
  controls, slider, progress, secondary and primary/default buttons.
- All 19 custom palettes, light Bubblegum, and Vanilla GNOME Light/Dark.
- A remembered local wallpaper, or the associated bundled default, when available.
  The backdrop is a centred, cover-fit illustration, not a reproduction of every
  GNOME wallpaper placement mode or animated/slideshow background.
- Qt's actual Fusion widget style and the same QPalette roles as Largo's
  maintained Qt integration. Vanilla Qt is neutral Fusion, not pixel-identical
  Adwaita. The first preview version samples GTK4 and Qt6; GTK3, Qt5, QML and
  application-specific interfaces do not have separate sample pages.

The samples are visual images rendered on demand by the native toolkits. They
are not interactive applications or fixed screenshots for each preset. Apps
with their own interfaces can differ. GNOME Shell, window-manager frames, icons
and application-specific adapters are not simulated by these widget samples.

## Isolation and responsiveness

Preview does not call Apply, app enrollment, wallpaper publication or recovery.
GTK renders on a private Broadway display with Unix sockets, no HTTP network
listener and no host display connection. Qt renders offscreen. Both use private
HOME/XDG paths, an in-memory GSettings backend, no live session bus and no inherited
GTK/Qt palette overrides. Files are disposable; the picker keeps at most eight
completed results in an in-memory cache for its lifetime.

Rendering is debounced and asynchronous. A new selection cancels the preceding
process group, discards stale results and replaces the sample only with the
selected theme. Closing the picker cancels its worker. An unavailable toolkit
gets its own error and **Retry** while the other sample remains usable; preview
failure does not disable Apply. Scale changes request a fresh high-DPI rendering.

Qt preview needs Fedora **`python3-pyqt6-base`**. It is included in the standard
dependency list, in-app component setup and generated RPM requirements. Existing
source installations can use **Set up app themes** to install missing components.
The source installer itself remains unprivileged and does not install RPMs.

## Future theme editor boundary

`src/preview.py` accepts a plain draft containing `definition`, `mode`, optional
`wallpaper`, and `scale` (1–3). `definition=None` means stock GTK and neutral Qt;
otherwise it is the same palette definition consumed by `NoctaliaRenderer`.
`draft(engine, name)` only resolves existing presets and wallpaper memory.
`prepare(data, templates, directory)` and `Job` do not require a registered name
and never publish a palette.

A future editor can pass an unsaved definition and wallpaper path directly.
Saving, validation feedback, theme naming and editor widgets are future work.
GTK light-mode finishing is shared with Apply in `renderer.gtk_css`; Qt roles are
shared through `qt_support.palette`. Keep those rendering rules shared when
adding future controls or editor features.

## Local inspection and verification

To browse working-tree previews without installing or applying anything:

```bash
python3 -B tools/preview-demo.py
```

This opens a separate read-only development window with a theme selector. It
uses the source palettes/templates and the installed native GTK/Qt dependencies.

```bash
python3 -B -m unittest discover -s tests
python3 -B tools/check-preview.py --output build/preview-native
python3 -B tools/check-preview-ui.py --output build/preview-ui
```

The native check requires Python Pillow for pixel inspection in addition to
runtime dependencies. It renders all 21 presets, checks native surface pixels,
renders a modified unsaved 2× draft, verifies cancellation and retains PNGs.
The UI check installs into a temporary home, exercises actual selection,
stale-result handling, narrow/wide layout, unavailable/retry states and close,
and verifies byte-identical configuration/state throughout preview use.
Neither command opens the user's desktop applications or applies a theme there.
