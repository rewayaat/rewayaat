/*
 * The four quiet reminders that the library takes support, all leading to /about#support:
 *
 *   - a bold "Support the library" under Contact in the footer of every page;
 *   - a line after the 5th narration of a chapter or narrator list, and after the 10th search
 *     result, until the reader closes it, then not for 30 days; a chapter that shows it does
 *     not also get the note below;
 *   - a note at the end of a chapter, at most once every 14 days;
 *   - a note after the reader copies a narration or its link, at most once every 30 days.
 *
 * rewayaat.info only (and a developer's machine). The Academy's mirror takes no money, and
 * the HTML has to be the same on every host so crawlers see one page, so nothing here is
 * in the markup: it is added by this script, on this host, after the page has loaded.
 *
 * A reader who has given (reached /about/thanks) sees none of them for 180 days. The About
 * page carries the ask itself, so it gets none either. Share cards, mail and the connector
 * never load this file.
 *
 * Every remembered date lives in localStorage, which a private window or a strict browser
 * can refuse. Each read and write is guarded, and a refusal means "never shown", so the
 * worst case is a reminder shown slightly too often, never a broken page.
 */
(function () {
  var HOSTS = ['rewayaat.info', 'www.rewayaat.info', 'localhost', '127.0.0.1'];
  if (HOSTS.indexOf(location.hostname) < 0) { return; }

  var DAY = 864e5, now = Date.now();
  var GIVEN = 'rw.support.given', CHAPTER = 'rw.support.chapter', COPY = 'rw.support.copy';
  var LIST = 'rw.support.list';
  var prefix = window.I18N_LOCALE === 'ar' ? '/ar' : '';
  var path = location.pathname.replace(/^\/ar(?=\/|$)/, '') || '/';
  var ASK = prefix + '/about#support';

  function t(key, fallback) {
    var found = window.I18N && window.I18N[key];
    return found || fallback;
  }
  function remember(key) {
    try { localStorage.setItem(key, String(Date.now())); } catch (e) { /* not kept; see above */ }
  }
  function daysSince(key) {
    var at = 0;
    try { at = Number(localStorage.getItem(key)) || 0; } catch (e) { at = 0; }
    return at ? (now - at) / DAY : Infinity;
  }
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text) { node.textContent = text; }
    return node;
  }
  function askLink(cls, text) {
    var a = el('a', cls, text);
    a.href = ASK;
    return a;
  }

  if (path === '/about/thanks') { remember(GIVEN); return; }
  if (path === '/about' || daysSince(GIVEN) < 180) { return; }

  /* The last item under Contact in the footer, in bold. */
  function footerLine() {
    var columns = document.querySelectorAll('.site-footer .site-footer__grid .site-footer__links');
    var contact = columns[columns.length - 1];
    if (!contact || contact.querySelector('.support-footer__link')) { return; }
    contact.appendChild(askLink('support-footer__link', t('support.footer.link', 'Support the library')));
  }

  /* The line itself: two wordings, and CSS shows the short one on a phone so it stays within
     two lines. Closing any copy of it hides it for 30 days and calls onClose. */
  function supportLine(onClose) {
    var line = el('aside', 'support-line');
    line.setAttribute('aria-label', t('support.footer.link', 'Support the library'));
    var text = el('p', 'support-line__text');
    text.appendChild(el('span', 'support-line__long', t('support.list.text', 'Readers like you have helped bring the light of the Ahlul Bayt (a.s.) to thousands of people.') + ' '));
    text.appendChild(el('span', 'support-line__short', t('support.list.short', 'Readers like you brought the light of the Ahlul Bayt (a.s.) to thousands.') + ' '));
    text.appendChild(askLink('support-line__link', t('support.list.link', 'Help it reach further')));
    text.appendChild(document.createTextNode('.'));
    var close = el('button', 'support-line__close', '×');
    close.type = 'button';
    close.setAttribute('aria-label', t('js.close', 'Close'));
    close.addEventListener('click', function () {
      remember(LIST);
      line.remove();
      if (onClose) { onClose(); }
    });
    line.appendChild(text);
    line.appendChild(close);
    return line;
  }

  /*
   * A line between the 5th and 6th narrations of a chapter or a narrator's list, for a reader
   * who has read that far. The chapter filter can hide cards at any time, so the line follows
   * the 5th card the reader can see, and goes when fewer than 6 are left. Returns whether the
   * line was placed, so the chapter note is not added on the same page.
   */
  function listLine() {
    if (!/^\/(books|narrator)\//.test(path) || daysSince(LIST) < 30) { return false; }
    var entries = document.querySelectorAll('.hadith-entry');
    if (entries.length < 6) { return false; }
    var watch = null;
    var line = supportLine(function () { if (watch) { watch.disconnect(); } });

    function place() {
      var shown = [];
      for (var i = 0; i < entries.length; i++) {
        if (!entries[i].hidden && entries[i].offsetParent !== null) { shown.push(entries[i]); }
      }
      if (shown.length < 6) { line.remove(); return; }
      if (line.previousElementSibling !== shown[4]) { shown[4].after(line); }
    }
    place();
    if (!line.isConnected) { return false; }
    watch = 'MutationObserver' in window ? new MutationObserver(place) : null;
    if (watch) {
      for (var j = 0; j < entries.length; j++) { watch.observe(entries[j], { attributes: true, attributeFilter: ['hidden', 'style', 'class'] }); }
    }
    return true;
  }

  /*
   * Search results are drawn by Vue, so the results template carries an empty slot in the
   * 10th result when there are more than 10 (none in a reader's collection), and the line is
   * put into it here. Vue leaves a slot's contents alone, but a new search, filter or sort can
   * move the slot to another result as an empty one, so empty slots are watched for and filled.
   * On a page with the line, CSS hides that result's own ornament divider.
   */
  function searchLine() {
    if (path !== '/' || daysSince(LIST) < 30 || !('MutationObserver' in window)) { return; }
    var watch = new MutationObserver(fill);
    function fill() {
      // Until Vue has mounted, the results template sits in the page as raw HTML, its slot
      // still carrying v-if. Filling that one would bake a dead copy of the line into the
      // template Vue compiles, so only slots Vue has drawn are filled.
      var slots = document.querySelectorAll('[data-support-slot="search"]:not([v-if])');
      for (var i = 0; i < slots.length; i++) {
        if (!slots[i].firstChild) { slots[i].appendChild(supportLine(stop)); }
      }
    }
    function stop() {
      watch.disconnect();
      var lines = document.querySelectorAll('[data-support-slot="search"] .support-line');
      for (var i = 0; i < lines.length; i++) { lines[i].remove(); }
    }
    fill();
    watch.observe(document.body, { childList: true, subtree: true });
  }

  /* Counted as shown only once it is actually on screen, so a reader who never scrolls to
     the end of a chapter does not use up the fortnight. */
  function chapterNote() {
    var slot = document.querySelector('[data-support-slot="chapter"]');
    if (!slot || daysSince(CHAPTER) < 14) { return; }
    var note = el('aside', 'support-note');
    note.setAttribute('aria-label', t('support.footer.link', 'Support the library'));
    note.appendChild(el('span', 'support-note__mark', '۞'));
    note.appendChild(el('p', 'support-note__text', t('support.chapter.text', 'If this chapter was of benefit to you, help carry the light further.')));
    note.appendChild(askLink('support-note__link', t('support.footer.link', 'Support the library')));
    slot.appendChild(note);
    if (!('IntersectionObserver' in window)) { remember(CHAPTER); return; }
    var seen = new IntersectionObserver(function (entries) {
      if (entries.some(function (e) { return e.isIntersecting; })) { remember(CHAPTER); seen.disconnect(); }
    }, { threshold: 0.6 });
    seen.observe(note);
  }

  /*
   * After a copy. The site copies from a dozen buttons across three scripts, all through
   * the async clipboard, so the clipboard is wrapped once here rather than each button
   * being taught about this. Only on this host: elsewhere the clipboard is left alone.
   * A copy the reader makes by selecting text is theirs, and is not watched.
   */
  var toastOpen = false;
  function afterCopy() {
    if (toastOpen || daysSince(COPY) < 30) { return; }
    toastOpen = true;
    remember(COPY);
    // After the site's own "Copied" note, not on top of it.
    setTimeout(showCopyNote, 1600);
  }
  function showCopyNote() {
    var box = el('aside', 'support-toast');
    box.setAttribute('role', 'status');
    var close = el('button', 'support-toast__close', '×');
    close.type = 'button';
    close.setAttribute('aria-label', t('js.close', 'Close'));
    var quote = el('a', 'support-toast__quote', 'زَكاةُ العِلْمِ نَشْرُهُ');
    quote.href = prefix + '/hadith/Ghurar-al-Hikam-Amidi:6946';
    quote.lang = 'ar';
    quote.dir = 'rtl';
    box.appendChild(close);
    box.appendChild(quote);
    box.appendChild(el('p', 'support-toast__text', t('support.copy.text', 'Imam Ali (a.s.): the zakat of knowledge is spreading it. Thank you for sharing.')));
    box.appendChild(askLink('support-toast__link', t('support.copy.link', 'How the library is kept running')));
    document.body.appendChild(box);
    requestAnimationFrame(function () { box.classList.add('is-in'); });
    var timer = setTimeout(dismiss, 12000);
    function dismiss() {
      clearTimeout(timer);
      box.classList.remove('is-in');
      setTimeout(function () { box.remove(); toastOpen = false; }, 400);
    }
    close.addEventListener('click', dismiss);
    // Reading it should not race the timer.
    box.addEventListener('mouseenter', function () { clearTimeout(timer); });
    box.addEventListener('mouseleave', function () { timer = setTimeout(dismiss, 5000); });
  }
  var clip = navigator.clipboard;
  if (clip) {
    ['writeText', 'write'].forEach(function (name) {
      var original = clip[name];
      if (typeof original !== 'function') { return; }
      try {
        clip[name] = function () {
          var done = original.apply(clip, arguments);
          if (done && done.then) { done.then(afterCopy, function () { /* nothing was copied */ }); }
          return done;
        };
      } catch (e) { /* a browser that will not let it be wrapped simply shows no note */ }
    });
  }

  function start() { footerLine(); searchLine(); if (!listLine()) { chapterNote(); } }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', start); } else { start(); }
})();
