// Apply the reader theme through the simulation's live Projector Mode preference.
(() => {
  const origin = 'https://openlyceum.github.io';
  const selector = 'iframe[src^="' + origin + '/"]';
  const root = document.documentElement;
  const currentProfile = () => root.classList.contains('dark') ? 'default' : 'projector';
  let profile = currentProfile();

  function sync(frame) {
    frame.contentWindow?.postMessage({ type: 'openlyceum:setColorProfile', profile }, origin);
  }

  // Capture load for late and lazy frames, including client-side chapter changes.
  document.addEventListener('load', event => {
    if (event.target instanceof HTMLIFrameElement && event.target.matches(selector)) sync(event.target);
  }, true);
  new MutationObserver(() => {
    if (profile === currentProfile()) return;
    profile = currentProfile();
    document.querySelectorAll(selector).forEach(sync);
  }).observe(root, { attributeFilter: ['class'] });
  document.querySelectorAll(selector).forEach(sync);
})();
