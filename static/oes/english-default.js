/* English is the default. With ?lang=zh, data-zh texts replace the English ones and bilingual text stays. */
(function () {
  'use strict';
  const zh = new URLSearchParams(location.search).get('lang') === 'zh', CJK = /[\u3400-\u9fff]/;
  if (zh) {
    document.documentElement.lang = 'zh';
    for (const n of document.querySelectorAll('[data-zh]')) n.textContent = n.dataset.zh;
    return;
  }
  // Drop the Chinese half of "English / 中文" labels and Chinese sentences after English ones.
  const english = text => text.split(' / ').filter((part, i) => i === 0 || !CJK.test(part)).join(' / ')
    .split(/(?<=[。！？；]|[.!?]\s)/).filter(part => !CJK.test(part)).join('')
    || text.split(/\s*[·/]\s*/).filter(part => !CJK.test(part)).join(' · ');
  function clean(node) {
    if (node.nodeType === 3) {
      const host = node.parentElement, text = node.nodeValue;
      if (!host || !CJK.test(text) || text.trim() === '中文' || host.closest('script,style,textarea') || /中文 · /.test(text)) return;
      if (host.tagName === 'OPTION' && !host.hasAttribute('value')) host.setAttribute('value', host.value);
      node.nodeValue = english(text);
    } else if (node.nodeType === 1) {
      for (const child of [...node.childNodes]) clean(child);
    }
  }
  clean(document.body);
  new MutationObserver(list => {
    for (const m of list) m.type === 'characterData' ? clean(m.target) : m.addedNodes.forEach(clean);
  }).observe(document.body, {subtree: true, childList: true, characterData: true});
  if (/mass-response/.test(location.pathname)) {
    const link = document.createElement('a'), url = new URL(location.href);
    url.searchParams.set('lang', 'zh'); link.href = url.href; link.textContent = '中文';
    link.style.cssText = 'display:inline-block;margin:.4rem 1rem';
    document.body.prepend(link);
  }
})();
