// Tidies the stored analysis texts for the page: brackets left empty when a source label was removed, and minus signs
// in the site's form (−%12,0, −14.734,0) instead of the model's (%-12,0, -14.734,0). Tested in tests/frontend/aitext.test.cjs.
(function (root) {
  const clean = text => String(text || '')
    .replace(/[ \t]*\(\s*[,;.]*\s*\)/g, '')
    .replace(/\(\s*[,;]\s*/g, '(').replace(/\s*[,;]\s*\)/g, ')')
    .replace(/%\s?[-−](?=\d)/g, '−%')
    .replace(/(^|[\s(:])-(?=%?\d)/gm, '$1−');
  const api = { clean };
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.AiText = api;
})(typeof window !== 'undefined' ? window : globalThis);
