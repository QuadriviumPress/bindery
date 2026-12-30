export function navigate(event) {
  if (event.defaultPrevented || event.repeat || event.isComposing ||
      event.ctrlKey || event.metaKey || event.altKey || event.shiftKey ||
      ![document.body, document.documentElement].includes(event.target) ||
      event.target.isContentEditable || !document.getSelection()?.isCollapsed ||
      document.querySelector('dialog[open], [aria-modal="true"]')) return;
  const direction = event.key === 'ArrowRight' ? 'next' : event.key === 'ArrowLeft' ? 'prev' : null;
  if (!direction) return;
  const label = direction === 'next' ? 'Next page' : 'Previous page';
  const link = document.querySelector(`a.myst-footer-link-${direction}, a[rel="${direction}"], a[aria-label="${label}"]`);
  if (link?.href) {
    event.preventDefault();
    link.click();
  }
}

export function install(html) {
  if (!html.includes('name="generator" content="mystmd"')) return html;
  const tag = `<script id="myst-keyboard">document.addEventListener('keydown', ${navigate});</script>`;
  const clean = html.replace(/<script id="myst-keyboard">[\s\S]*?<\/script>/g, '');
  if (!clean.includes('</body>')) throw new Error('Missing closing body on MyST page');
  return clean.replace('</body>', () => tag + '</body>');
}
