/*
 * Switching tabs on a narrator's page without fetching his page again.
 *
 * The tabs are ordinary links to ordinary URLs — «/teachers-and-students», «?tab=narrations»
 * — and they must stay that
 * way: a crawler follows them, a reader shares them, and a reader without script needs
 * them to work. But the whole page was being rebuilt to change the half of it below the
 * tab strip, so his name, his standing, the ledger and the chronology were thrown away and
 * drawn again on every click, and the page flashed white in between.
 *
 * So the link is still a link, and this only shortens the journey: fetch the page the link
 * points at, take the one region the tabs switch, put it in place of the current one, and
 * tell the history where we are. Anything that goes wrong — a slow network, a 500, a
 * response that does not parse — falls back to letting the browser follow the link itself.
 */
(function () {
    "use strict";

    var REGION = "narrator-view";
    var region = document.getElementById(REGION);
    if (!region) {
        return;
    }

    function tabs() {
        return Array.prototype.slice.call(document.querySelectorAll(".narrator-tab"));
    }

    /* Scripts that bind to elements rather than to the document — the fold on a long
       entry, for one — have to be told that the elements under them are new. */
    function announce() {
        document.dispatchEvent(new CustomEvent("rewayaat:view-swapped",
                                               {detail: {root: region}}));
    }

    function mark(url) {
        var here = url.split("#")[0];
        tabs().forEach(function (tab) {
            var mine = (tab.getAttribute("href") || "").split("#")[0];
            tab.classList.toggle("is-active", mine === here);
        });
    }

    /* Each element matched in the page fetched, laid over its twin here, where the two
       pages hold the same number of them. */
    function follow(parsed, selector, copy) {
        var mine = document.querySelectorAll(selector);
        var theirs = parsed.querySelectorAll(selector);
        if (mine.length !== theirs.length) {
            return;
        }
        for (var i = 0; i < mine.length; i++) {
            copy(mine[i], theirs[i]);
        }
    }

    function swap(html, url) {
        var parsed = new DOMParser().parseFromString(html, "text/html");
        var incoming = parsed.getElementById(REGION);
        if (!incoming) {
            return false;
        }
        region.innerHTML = incoming.innerHTML;
        // Teachers & students is a page of its own, one crumb deeper than the overview, and
        // its Arabic twin is a different address: the trail and the language toggle above
        // the region have to follow the tab, or they name the page the reader just left.
        follow(parsed, ".hub-crumbs", function (here, there) {
            here.innerHTML = there.innerHTML;
        });
        follow(parsed, "a[hreflang]", function (here, there) {
            here.setAttribute("href", there.getAttribute("href"));
        });
        if (parsed.title) {
            document.title = parsed.title;
        }
        showing = url;
        mark(url);
        announce();
        return true;
    }

    function busy(on) {
        region.classList.toggle("is-loading", on);
        region.setAttribute("aria-busy", on ? "true" : "false");
        var strip = document.querySelector(".narrator-tabs");
        if (strip) { strip.classList.toggle("is-loading", on); }
    }

    var inFlight = null;
    var showing = window.location.pathname + window.location.search;

    function go(url, push) {
        if (inFlight) {
            inFlight.abort();
        }
        var controller = new AbortController();
        inFlight = controller;
        // The tab answers the finger at once; its page is a second behind.
        mark(url);
        busy(true);
        fetch(url, {signal: controller.signal, headers: {"X-Requested-With": "fetch"}})
            .then(function (response) {
                if (!response.ok) {
                    throw new Error(String(response.status));
                }
                return response.text();
            })
            .then(function (html) {
                inFlight = null;
                busy(false);
                if (!swap(html, url)) {
                    window.location.href = url;
                    return;
                }
                if (push) {
                    window.history.pushState({narratorView: url}, "", url);
                }
                // The reader asked for a different reading of the same man, so put him at
                // the top of it rather than wherever he happened to be scrolled to.
                var strip = document.querySelector(".narrator-tabs");
                if (strip && window.getComputedStyle(strip).position === "sticky") {
                    // On a phone the strip stays on screen, so it is the region that is
                    // brought up to it (its scroll-margin is the strip's own height).
                    if (region.getBoundingClientRect().top < strip.getBoundingClientRect().bottom) {
                        region.scrollIntoView({block: "start"});
                    }
                } else if (strip && strip.getBoundingClientRect().top < 0) {
                    strip.scrollIntoView({block: "start", behavior: "smooth"});
                }
            })
            .catch(function (error) {
                if (error && error.name === "AbortError") {
                    return;
                }
                inFlight = null;
                busy(false);
                window.location.href = url;
            });
    }

    // What a phone folds away under his name.
    var more = document.querySelector("[data-rijal-more]");
    if (more) {
        more.addEventListener("click", function () {
            var open = more.getAttribute("aria-expanded") !== "true";
            more.setAttribute("aria-expanded", open ? "true" : "false");
            more.parentElement.classList.toggle("is-open", open);
        });
    }

    document.addEventListener("click", function (event) {
        var tab = event.target.closest && event.target.closest(".narrator-tab");
        if (!tab || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
            return;
        }
        var url = tab.getAttribute("href");
        if (!url || url.charAt(0) !== "/") {
            return;
        }
        event.preventDefault();
        if (tab.classList.contains("is-active")) {
            return;
        }
        go(url, true);
    });

    // Back and forward move between tabs the same way they would have if each had been a
    // page load, because as far as the history is concerned each of them was one. The entry
    // the reader arrived on carries no state of its own, so it is given one here: without
    // it, going back from the second tab changed the URL and left the first tab unopened.
    window.history.replaceState({narratorView: window.location.pathname
                                 + window.location.search}, "");

    window.addEventListener("popstate", function (event) {
        // Not for an entry that never changed the view, such as the phone's note editor.
        if (event.state && event.state.narratorView && event.state.narratorView !== showing) {
            go(event.state.narratorView, false);
        }
    });
}());
