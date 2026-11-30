// Local appearance-only bridge. Never accepts a caller-supplied path.
const largoIconColors = new WeakMap();
ipcMain.handle('largo-palette-read', (event) => {
  if (!event.senderFrame || !event.senderFrame.url.startsWith('oc://renderer/')) return null;
  try {
    const path = join(homedir(), '.local/state/noctalia/application-themes/opencode-desktop.json');
    if (statSync(path).size > 32768) return null;
    const data = JSON.parse(readFileSync(path, 'utf8'));
    const color = data.enabled ? data.variant?.palette?.ink : '#808080';
    const win = BrowserWindow.fromWebContents(event.sender);
    if (win && /^#[0-9a-f]{6}$/i.test(color) && largoIconColors.get(win) !== color) {
      const rgb = Buffer.from(color.slice(1), 'hex');
      const bitmap = Buffer.alloc(128 * 128 * 4);
      for (let y = 16; y < 112; y++) for (let x = 16; x < 112; x++) {
        if (x >= 37 && x < 91 && y >= 37 && y < 91) continue;
        const i = (y * 128 + x) * 4;
        bitmap[i] = rgb[2]; bitmap[i+1] = rgb[1]; bitmap[i+2] = rgb[0]; bitmap[i+3] = 255;
      }
      win.setIcon(nativeImage.createFromBitmap(bitmap, {width: 128, height: 128}));
      largoIconColors.set(win, color);
    }
    return data;
  } catch { return null; }
});
