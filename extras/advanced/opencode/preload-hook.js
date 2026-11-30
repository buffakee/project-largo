// A read-only appearance endpoint, separate from OpenCode's original API.
electron.contextBridge.exposeInMainWorld('largoAppearance', {
  read: () => electron.ipcRenderer.invoke('largo-palette-read')
});
