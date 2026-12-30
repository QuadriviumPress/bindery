// The book theme replaces article content on client-side navigation.
(() => {
  const controls = [
    'button.myst-search-bar',
    '.myst-fm-author-popover', 'a.myst-footer-link',
    'article a[href^="#"][title^="Link to "]',
    '.myst-skip-to-article', '.myst-primary-sidebar-footer'
  ].join(',');
  function repair(element) {
    if (element.matches('button.myst-search-bar')) {
      if (!element.hasAttribute('aria-labelledby') && !element.getAttribute('aria-label')?.trim()) {
        element.setAttribute('aria-label', 'Search this book');
      }
      return;
    }
    if (element.matches('.myst-skip-to-article, .myst-primary-sidebar-footer')) {
      if (!element.hasAttribute('role')) {
        const skip = element.matches('.myst-skip-to-article');
        element.setAttribute('role', skip ? 'navigation' : 'complementary');
        if (!element.hasAttribute('aria-label')) element.setAttribute('aria-label', skip ? 'Skip links' : 'Reader credits');
      }
      return;
    }
    const text = element.textContent.replace(/\s+/g, ' ').trim();
    if (!text) return;
    const current = element.getAttribute('aria-label');
    let label;
    if (element.matches('.myst-fm-author-popover')) {
      label = text + ' — Author details';
    } else if (element.matches('.myst-footer-link')) {
      const direction = element.matches('.myst-footer-link-prev') ? 'Previous' : 'Next';
      // Both the group and the destination are visible. Use the native link
      // name so changes to either are picked up during chapter navigation.
      if (current !== null) element.removeAttribute('aria-label');
      element.setAttribute('aria-description', direction + ' page');
      return;
    } else {
      // Preserve descriptive names on icon-only permalinks and return arrows.
      if (!/[\p{L}\p{N}]/u.test(text) || (current !== element.title && !current?.endsWith(' — ' + element.title))) return;
      label = text + ' — ' + element.title;
    }
    if (label !== current) element.setAttribute('aria-label', label);
  }
  function scan(root) {
    if (root.matches?.(controls)) repair(root);
    root.querySelectorAll(controls).forEach(repair);
  }
  function start() {
    scan(document);
    new MutationObserver(records => {
      for (const record of records) {
        const target = record.target.nodeType === 3 ? record.target.parentElement : record.target;
        const control = target?.closest?.(controls);
        if (control) repair(control);
        for (const node of record.addedNodes) if (node.nodeType === 1) scan(node);
      }
    }).observe(document.body, { subtree: true, childList: true, characterData: true,
      attributes: true, attributeFilter: ['aria-label'] });
  }
  if (document.readyState === 'complete') start();
  else window.addEventListener('load', start, { once: true });
})();
