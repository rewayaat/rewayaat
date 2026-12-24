/*
 * What a signed-out reader sees on asking for something that needs an account.
 *
 * It says why before it takes anybody anywhere: being sent straight to a sign-in page reads as
 * something having gone wrong, and loses their place. Shared by both card renderers. Once they
 * have signed in they are brought back to the narration, and what they asked for opens
 * (my-notes.js reads what is remembered here).
 */
(function () {
    'use strict';

    var RESUME = 'rewayaat_after_signin';
    var open = null;

    function t(key, fallback) {
        var value = (window.I18N || {})[key];
        return (typeof value === 'string' && value.length) ? value : fallback;
    }

    function close() {
        if (!open) { return; }
        clearTimeout(open.timer);
        open.node.remove();
        open = null;
    }

    function link(mode, className, label, wanted) {
        var node = document.createElement('a');
        var here = window.location.pathname + window.location.search + window.location.hash;
        node.className = className;
        node.href = (window.I18N_LOCALE === 'ar' ? '/ar' : '') + '/signin.html?mode=' + mode + '&return=' + encodeURIComponent(here);
        node.rel = 'nofollow';
        node.textContent = label;
        node.addEventListener('click', function () {
            if (!wanted) { return; }
            try { sessionStorage.setItem(RESUME, JSON.stringify({ id: wanted.id, what: wanted.what, at: Date.now() })); } catch (e) { /* blocked */ }
        });
        return node;
    }

    /**
     * @param message why an account is needed
     * @param wanted  {id: hadith id, what: 'note' or 'save'} to carry on with afterwards, if anything
     * @param from    the button pressed, which gets the focus back
     */
    window.rwySignInPrompt = function (message, wanted, from) {
        close();
        var node = document.createElement('div');
        node.className = 'signin-prompt';
        node.setAttribute('role', 'dialog');
        node.setAttribute('aria-label', message);
        var text = document.createElement('p');
        text.className = 'signin-prompt__text';
        text.textContent = message;
        var actions = document.createElement('div');
        actions.className = 'signin-prompt__actions';
        actions.appendChild(link('login', 'signin-prompt__go', t('prompt.signIn', 'Sign in'), wanted));
        actions.appendChild(link('register', 'signin-prompt__new', t('prompt.register', 'Create an account'), wanted));
        var shut = document.createElement('button');
        shut.type = 'button';
        shut.className = 'signin-prompt__close';
        shut.setAttribute('aria-label', t('prompt.close', 'Close'));
        shut.textContent = '×';
        function dismiss() {
            close();
            if (from && from.isConnected) { from.focus({ preventScroll: true }); }
        }
        shut.addEventListener('click', dismiss);
        node.addEventListener('keydown', function (event) { if (event.key === 'Escape') { dismiss(); } });
        [text, actions, shut].forEach(function (part) { node.appendChild(part); });
        document.body.appendChild(node);
        open = { node: node, timer: null };
        // Long enough to read twice, and never while it is being used.
        function wait() { open.timer = setTimeout(function () { if (open && open.node === node) { close(); } }, 12000); }
        function hold() { if (open) { clearTimeout(open.timer); } }
        node.addEventListener('mouseenter', hold);
        node.addEventListener('mouseleave', function () { if (open && !node.contains(document.activeElement)) { hold(); wait(); } });
        node.addEventListener('focusin', hold);
        actions.firstChild.focus({ preventScroll: true });
        // Focus is there for the keyboard; it should not keep it up for somebody who used a mouse.
        wait();
    };

    /** What they were after when they went to sign in, once, or null. */
    window.rwySignInResume = function () {
        try {
            var wanted = JSON.parse(sessionStorage.getItem(RESUME));
            sessionStorage.removeItem(RESUME);
            return wanted && Date.now() - wanted.at < 30 * 60 * 1000 ? wanted : null;
        } catch (e) { return null; }
    };
}());
