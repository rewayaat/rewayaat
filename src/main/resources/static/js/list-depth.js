/*
 * How far readers get down a list of narrations, sent to GA4 as two anonymous counts:
 *
 *   list_view      a list long enough to carry the support line was shown: 6 or more
 *                  narrations in a chapter or narrator list, 11 or more search results;
 *   list_depth_5   the reader scrolled past the 5th narration of a chapter or narrator list;
 *   list_depth_10  the reader scrolled past the 10th search result.
 *
 * Those are where support-nudge.js puts its line on rewayaat.info, so
 * (list_depth_5 + list_depth_10) / list_view is the share of readers who reach it. Each event
 * fires at most once per page load and carries list_type: search, chapter or narrator (a
 * reader's own collections are left out). Nothing about the reader is stored or sent beyond
 * what GA4's page view already carries.
 *
 * "Past" means the bottom of the card has come up into the window, whether by scrolling or
 * because the screen is tall, so whatever follows it is on screen. Cards the chapter filter
 * has hidden are skipped, so the 5th card is the 5th the reader can see. Search results arrive
 * after the page has loaded and are revealed in batches as the reader scrolls, so the list is
 * looked for again on every scroll rather than once.
 */
(function () {
  var path = location.pathname.replace(/^\/ar(?=\/|$)/, '') || '/';
  var collection = /[?&]collection_id=[^&]/.test(location.search);
  var listType = path.indexOf('/books/') === 0 ? 'chapter'
      : path.indexOf('/narrator/') === 0 ? 'narrator'
      : path === '/' && !collection ? 'search' : null;
  if (!listType) { return; }
  // The line sits after the 10th search result and the 5th card anywhere else.
  var DEPTHS = listType === 'search' ? [10] : [5];
  var MIN_LIST = DEPTHS[0] + 1;

  var viewed = false, reached = {}, pending = false;

  function send(name) {
    if (typeof gtag === 'function') { gtag('event', name, { list_type: listType }); }
  }
  function shownCards() {
    var all = document.querySelectorAll('.hadith-entry');
    var shown = [];
    for (var i = 0; i < all.length; i++) {
      if (!all[i].hidden && all[i].offsetParent !== null) { shown.push(all[i]); }
    }
    return shown;
  }
  function check() {
    pending = false;
    var cards = shownCards();
    if (cards.length < MIN_LIST) { return; }
    if (!viewed) { viewed = true; send('list_view'); }
    var bottom = window.innerHeight || document.documentElement.clientHeight;
    DEPTHS.forEach(function (n) {
      if (!reached[n] && cards[n - 1].getBoundingClientRect().bottom <= bottom) {
        reached[n] = true;
        send('list_depth_' + n);
      }
    });
    if (DEPTHS.every(function (n) { return reached[n]; })) {
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onScroll);
      clearInterval(waiting);
    }
  }
  function onScroll() {
    if (pending) { return; }
    pending = true;
    setTimeout(check, 250);
  }

  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', onScroll, { passive: true });
  // Search results come in after load; look for them for the first 15 seconds even
  // without a scroll, so a list that is shown but never scrolled still counts as viewed.
  var tries = 0;
  var waiting = setInterval(function () {
    check();
    if (viewed || ++tries >= 15) { clearInterval(waiting); }
  }, 1000);
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', check); } else { check(); }
})();
