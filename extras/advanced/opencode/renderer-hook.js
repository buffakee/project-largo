// Reuse the app's complete native token generators; preserve stock selection.
if (window.largoAppearance && location.origin === 'oc://renderer') {
  let last = '', style, busy = false, activeMode;
  const root = document.documentElement;
  const observer = new MutationObserver(() => {
    if (activeMode && root.dataset.colorScheme !== activeMode) root.dataset.colorScheme = activeMode;
  });
  observer.observe(root, {attributes: true, attributeFilter: ['data-color-scheme']});
  async function updateLargo() {
    if (busy) return;
    busy = true;
    try {
      const data = await window.largoAppearance.read();
      const serialized = JSON.stringify(data);
      if (serialized === last) return;
      if (!data || data.enabled !== true) {
        style?.remove(); style = undefined;
        if (activeMode) {
          activeMode = undefined;
          const scheme = localStorage.getItem('opencode-color-scheme') || 'system';
          root.dataset.colorScheme = scheme === 'system' ? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light') : scheme;
        }
        last = serialized;
        return;
      }
      if (!['dark', 'light'].includes(data.mode) || !data.variant?.palette) return;
      const color = /^#[0-9a-f]{6}$/i;
      for (const group of [data.variant.palette, data.variant.overrides, data.variant.v2Overrides]) {
        if (!group || Object.entries(group).some(([k,v]) => !/^[a-zA-Z0-9-]+$/.test(k) || !color.test(v))) return;
      }
      if (!color.test(data.selection) || !color.test(data.selectionText)) return;
      const dark = data.mode === 'dark';
      const tokens = {...resolveThemeVariant(data.variant, dark), ...resolveThemeVariantV2(data.variant, dark)};
      const css = ':root{color-scheme:' + data.mode + ' !important;--text-mix-blend-mode:normal !important;' +
        Object.entries(tokens).map(([k,v]) => '--' + k + ':' + v + ' !important;').join('') +
        'background-color:' + data.variant.palette.neutral + ' !important;}' +
        '::selection{background:' + data.selection + ' !important;color:' + data.selectionText + ' !important;}';
      if (!style) { style = document.createElement('style'); style.id = 'project-largo-desktop'; document.head.append(style); }
      style.textContent = css;
      activeMode = data.mode;
      root.dataset.colorScheme = activeMode;
      last = serialized;
    } catch (error) { console.warn('Project Largo appearance could not be refreshed:', String(error)); }
    finally { busy = false; }
  }
  void updateLargo();
  setInterval(updateLargo, 1500);
}
