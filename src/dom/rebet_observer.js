(() => {
  if (window.__rkDom && window.__rkDom.installed) {
    return { ok: true, installed: true, revision: window.__rkDom.revision };
  }

  let revision = 0;
  let scheduled = false;

  const commit = () => {
    scheduled = false;
    revision += 1;
    if (window.__rkDom) window.__rkDom.revision = revision;
  };

  const schedule = () => {
    if (scheduled) return;
    scheduled = true;
    if (typeof requestAnimationFrame === "function") {
      requestAnimationFrame(commit);
    } else {
      setTimeout(commit, 16);
    }
  };

  const observer = new MutationObserver(() => schedule());

  const root = document.body;

  observer.observe(root, {
    subtree: true,
    childList: true,
    characterData: true,
    attributes: true,
    attributeFilter: [
      "data-tcm-string",
      "data-tcm-color",
      "data-community-card-index",
      "data-pot-target",
      "data-request-seat-anchor",
      "data-hole-card",
      "data-seat-number",
      "title",
    ],
  });

  window.__rkDom = { installed: true, revision: 0, observer };
  schedule();

  return { ok: true, installed: true, revision: 0 };
})();