const test = require('node:test');
const assert = require('node:assert/strict');

// The Teachers & students tab can arrive after the page has loaded (narrator-tabs.js swaps it
// in), so its strings may not exist when narrator-pairs.js runs. The counts must work anyway.
test('a count opens when its tab was swapped in after the page loaded', () => {
    let onClick = null;
    let strings = null;
    const fetched = [];
    const list = { hidden: true, dataset: {}, textContent: '', appendChild() {} };
    const button = {
        dataset: { pair: '/v1/narrators/a/with/b' },
        expanded: 'false',
        getAttribute() { return this.expanded; },
        setAttribute(name, value) { this.expanded = value; },
        closest(selector) {
            return selector === '.chains__open' ? this : { querySelector() { return list; } };
        }
    };
    global.document = {
        getElementById() { return strings; },
        addEventListener(name, handler) { onClick = handler; },
        createElement() { return { remove() {} }; }
    };
    global.fetch = (url) => { fetched.push(url); return new Promise(() => {}); };

    require('../../main/resources/static/js/narrator-pairs.js');
    assert.ok(onClick, 'the script gave up because the tab was not there yet');

    strings = { dataset: { loading: 'Loading' } };
    onClick({ target: button });
    assert.equal(list.hidden, false);
    assert.deepEqual(fetched, ['/v1/narrators/a/with/b?page=1']);
});
