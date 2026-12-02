# Dot Pad connection

Self-contained: everything that talks to a physical Dot Pad lives in this folder.

| File | Role |
|---|---|
| `hardware.mjs` | USB pad over Web Serial (`SerialPad`), the Bluetooth button wiring, and the hand-tracking WebSocket client. Loaded by `engine/web/game.html` as a module. |
| `bluetooth-pad.mjs` | Bluetooth pad through Dot Inc.'s DotPadSDK (`BluetoothPad`), imported on demand by `hardware.mjs`. |
| `vendor/` | Dot Inc.'s `DotPadSDK-3.0.3.js` and `DotPadSDK-3.0.3.d.ts`, committed unmodified with permission (see the root README, "License note"); `.gitattributes` keeps their exact bytes. If they are missing or damaged, `install-windows.bat --with-pad` / `install-mac.command --with-pad` or `python engine/launcher/prepare_pad.py` downloads them again (pinned size and SHA-256). The SDK loads `liblouis.js` (not included) only for its text-to-braille translation, which the game never calls. `package.json` marks the folder as ES modules. Without the SDK the Bluetooth button reports that it is unavailable; USB and hand tracking still work. |

**Cell bytes.** Both pads get one byte per 2 × 4 cell, but the two areas read it differently. The graphic area (lines 1–10, graphic mode) uses column order: the left column's rows 1–4 in bits 0–3, the right column's in bits 4–7 (`packCells`). The lower 20-cell line (line 0, text mode) uses braille dot order, as in Unicode braille (U+2800 + byte): the left column is dots 1, 2, 3, 7 and the right column dots 4, 5, 6, 8 (`packTextCells`). Packing the text line in column order shifts the right column down one row; a full bar hides it, because every bit is set.

The page talks to this folder only through `window.DotdewInput` (key and pointer input) and the `dotdew-state` event (frames to draw). The old URLs `/static/hardware.mjs`, `/static/bluetooth-pad.mjs` and `/static/vendor/…` still resolve (`engine/server/routes/static.py`).

Tests: `engine/tests/js/pad/`. Both files cannot load their modules yet and report one known failure each (follow-ups F3, F4).
