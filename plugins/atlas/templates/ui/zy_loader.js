/**
 * Zypheryon loader helper. Plain browser JS, no dependencies.
 * Markup lives in the page (zy_loader.html); this only shows, retitles and hides it.
 *
 *   zyLoader.show('Loading reconciliation data');   // before the first data call
 *   zyLoader.hide();                                // after success or error
 */
(function (root) {
  'use strict';
  var FADE_MS = 200;

  function node() { return document.getElementById('zy-loader'); }

  var zyLoader = {
    /** @param {string} [message] Caption that says what is loading. */
    show: function (message) {
      var el = node();
      if (!el) return;
      if (message) document.getElementById('zy-loader-caption').textContent = message;
      el.classList.remove('is-leaving');
      el.hidden = false;
      el.setAttribute('aria-busy', 'true');
    },
    /** Fades the loader out, then hides it. Safe to call twice. */
    hide: function () {
      var el = node();
      if (!el || el.hidden) return;
      el.setAttribute('aria-busy', 'false');
      el.classList.add('is-leaving');
      setTimeout(function () { el.hidden = true; el.classList.remove('is-leaving'); }, FADE_MS);
    },
    /**
     * Wraps an async load so the loader always clears, even when the call fails.
     * @param {string} message Caption.
     * @param {function(): Promise} work The data call.
     * @returns {Promise}
     */
    wrap: function (message, work) {
      zyLoader.show(message);
      return Promise.resolve().then(work).finally(zyLoader.hide);
    }
  };

  root.zyLoader = zyLoader;
})(window);
