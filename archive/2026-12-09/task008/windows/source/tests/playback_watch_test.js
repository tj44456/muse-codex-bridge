'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm'), assert = require('assert');
const source = fs.readFileSync(path.join(__dirname, '../package/PlaybackWatch.js'), 'utf8');
const clone = value => JSON.parse(JSON.stringify(value));
let passed = 0;
function test(name, action) { action(); passed++; console.log('PASS: ' + name); }
class Events {
    constructor() { this.listeners = new Map(); this.history = []; }
    addEventListener(type, fn, options) {
        assert.equal(options.passive, true);
        if (!this.listeners.has(type)) this.listeners.set(type, new Set());
        this.listeners.get(type).add(fn); this.history.push({ type, fn });
    }
    removeEventListener(type, fn) { this.listeners.get(type)?.delete(fn); }
    emit(type, value) { for (const fn of [...(this.listeners.get(type) || [])]) fn(value); }
    count() { return [...this.listeners.values()].reduce((n, listeners) => n + listeners.size, 0); }
}
class Video extends Events {
    constructor() {
        super(); this.isConnected = true; this.currentTime = 12; this.playbackRate = 1;
        this.videoWidth = 1920; this.videoHeight = 1080; this.paused = false;
        this.seeking = false; this.ended = false; this.readyState = 4; this.networkState = 1;
        this.mediaKeys = {}; this.error = null; this.frames = 360; this.dropped = 0;
    }
    getVideoPlaybackQuality() { return { totalVideoFrames: this.frames, droppedVideoFrames: this.dropped }; }
}
function setup(videos = [new Video()]) {
    let now = 0, serial = 0, queries = 0;
    const timers = new Map(), allTimers = [], win = new Events();
    const doc = { videos, frames: [], querySelectorAll(type) { queries++; return type === 'video' ? this.videos : this.frames; } };
    const forbidden = () => { throw Error('SECRET: forbidden operation'); };
    for (const name of ['cookie', 'URL', 'title', 'body', 'documentElement']) Object.defineProperty(doc, name, { get: forbidden });
    const context = vm.createContext({ window: win, document: doc, performance: { now: () => now },
        fetch: forbidden, XMLHttpRequest: forbidden, localStorage: new Proxy({}, { get: forbidden }),
        navigator: new Proxy({}, { get: forbidden }),
        setTimeout(fn, ms) { const id = ++serial; timers.set(id, { fn, due: now + ms }); allTimers.push(fn); return id; },
        clearTimeout(id) { timers.delete(id); } });
    const installed = clone(vm.runInContext(source, context));
    assert.deepEqual(installed, { schema: 1, installed: true });
    return { win, doc, context, api: win.__tyPlaybackWatch, timers, allTimers,
        queryCount: () => queries,
        time(value) { now = value; },
        advance(ms) {
            now += ms;
            for (const [id, task] of [...timers]) if (task.due <= now) { timers.delete(id); task.fn(); }
        } };
}
function checkSchema(value) {
    assert.deepEqual(Object.keys(value).sort(), ['schema', 'ok', 'running', 'reason', 'elapsedMs', 'durationMs',
        'maxVideos', 'maxEvents', 'inspectedDocuments', 'blockedFrames', 'truncated', 'droppedEvents', 'videos', 'events'].sort());
    assert.equal(value.schema, 1);
    assert(value.elapsedMs >= 0 && value.elapsedMs <= value.durationMs);
    assert(value.videos.length <= value.maxVideos && value.events.length <= value.maxEvents);
    const fields = ['slot', 'present', 'time', 'rate', 'width', 'height', 'paused', 'seeking', 'ended',
        'readyState', 'networkState', 'frames', 'dropped', 'mediaKeysAttached', 'errorCode'].sort();
    for (const video of [...value.videos, ...value.events.map(event => event.video)]) {
        assert.deepEqual(Object.keys(video).sort(), fields); assert(video.slot >= 1 && video.slot <= 8);
    }
}

test('installation is passive; start/sample/report expose the fixed schema and measured numeric states', () => {
    const h = setup(); assert.equal(h.queryCount(), 0); assert.equal(h.timers.size, 0);
    checkSchema(clone(h.api.report())); assert.equal(h.api.report().reason, 'idle');
    let result = clone(h.api.start()); checkSchema(result); assert(result.running && result.ok);
    assert.equal(result.reason, 'started'); assert.equal(result.videos[0].width, 1920);
    assert.equal(h.doc.videos[0].count(), 12); assert.equal(h.win.count(), 4); assert.equal(h.timers.size, 1);
    h.advance(1000); h.doc.videos[0].currentTime = 13; h.doc.videos[0].frames = 390;
    result = clone(h.api.sample()); assert.equal(result.elapsedMs, 1000); assert.equal(result.videos[0].frames, 390);
    assert.equal(h.api.report().reason, 'sample');
});

test('encrypted and media events never inspect payload, page data, source URLs, keys or DOM identifiers', () => {
    const video = new Video(), forbidden = () => { throw Error('SECRET: private'); };
    for (const name of ['currentSrc', 'src', 'id', 'textContent', 'innerHTML', 'play', 'pause', 'load', 'setMediaKeys'])
        Object.defineProperty(video, name, { get: forbidden });
    video.mediaKeys = new Proxy({}, { get: forbidden });
    const h = setup([video]); h.api.start();
    const event = new Proxy({}, { get: forbidden, ownKeys: forbidden });
    for (const name of ['encrypted', 'waitingforkey', 'error', 'loadedmetadata', 'playing', 'waiting', 'stalled', 'emptied', 'loadstart', 'ended', 'pause', 'abort']) video.emit(name, event);
    const result = clone(h.api.sample()); checkSchema(result); assert.equal(result.events.length, 12);
    assert(!JSON.stringify(result).includes('SECRET')); assert(result.events.every(e => e.video.mediaKeysAttached));
});

test('options reject unknown fields, invalid bounds, accessors, symbols and arrays without disturbing running work', () => {
    const h = setup(); h.api.start({ durationMs: 2000, maxVideos: 2, maxEvents: 3 });
    const accessor = {}; Object.defineProperty(accessor, 'durationMs', { get() { throw Error('must not read'); } });
    const hidden = {}; Object.defineProperty(hidden, 'secret', { value: 'SECRET' });
    const invalid = [null, [], true, 'SECRET', 12, { durationMs: 999 }, { durationMs: 120001 },
        { durationMs: NaN }, { durationMs: Infinity }, { maxVideos: 0 }, { maxVideos: 9 }, { maxEvents: 129 },
        { maxEvents: 0 }, { maxEvents: 1.5 }, { extra: 'SECRET' }, { [Symbol('SECRET')]: 1 }, accessor, hidden];
    for (const input of invalid) {
        const result = clone(h.api.start(input)); assert.equal(result.ok, false); assert.equal(result.reason, 'invalid-options');
        assert.equal(result.durationMs, 2000); assert.equal(result.running, true); assert.equal(h.timers.size, 1);
        assert(!JSON.stringify(result).includes('SECRET'));
    }
});

test('duplicate start preserves current events, deadline and listeners', () => {
    const h = setup(); h.api.start({ durationMs: 2000 }); h.doc.videos[0].emit('playing'); h.advance(1000);
    const result = clone(h.api.start({ durationMs: 120000 })); assert.equal(result.reason, 'already-running');
    assert.equal(result.ok, false); assert.equal(result.events.length, 1); assert.equal(result.durationMs, 2000);
    assert.equal(h.doc.videos[0].count(), 12); h.advance(1000); assert.equal(h.api.report().reason, 'timeout');
});

test('event history retains only its bounded prefix and counts omitted events', () => {
    const h = setup(); h.api.start({ maxEvents: 3 });
    for (let n = 0; n < 100; n++) h.doc.videos[0].emit('waiting');
    const result = clone(h.api.sample()); assert.equal(result.events.length, 3); assert.equal(result.droppedEvents, 97);
    assert.equal(result.truncated, true); assert.equal(result.running, true); checkSchema(result);
});

test('eight lifetime slots cap listeners and replacement churn; slots do not get reused for another element', () => {
    const initial = Array.from({ length: 20 }, () => new Video()), h = setup(initial);
    const result = clone(h.api.start()); assert.equal(result.videos.length, 8); assert(result.truncated);
    assert.equal(initial.reduce((n, video) => n + video.count(), 0), 8 * 12);
    initial.forEach(video => { video.isConnected = false; }); h.doc.videos = [new Video()];
    const after = clone(h.api.sample()); assert(after.videos.every(video => !video.present));
    assert.equal(h.doc.videos[0].count(), 0); assert.equal(initial.reduce((n, video) => n + video.count(), 0), 0);
});

test('a removed element detaches then can reappear under its same local slot', () => {
    const video = new Video(), h = setup([video]); h.api.start(); h.doc.videos = [];
    assert.equal(h.api.sample().videos[0].present, false); assert.equal(video.count(), 0);
    h.doc.videos = [video]; const result = h.api.sample(); assert.equal(result.videos[0].slot, 1);
    assert.equal(result.videos[0].present, true); assert.equal(video.count(), 12);
});

test('newly discovered media gets a new slot and source boundary events remain visible', () => {
    const h = setup(); h.api.start(); h.doc.videos.push(new Video()); h.api.sample();
    h.doc.videos[1].emit('emptied'); h.doc.videos[1].emit('loadedmetadata');
    const result = h.api.sample(); assert.equal(result.videos.length, 2); assert.equal(result.events[0].video.slot, 2);
    assert.deepEqual(clone(result.events.map(event => event.type)), ['emptied', 'loadedmetadata']);
});

test('same-origin frames are read but inaccessible frames are counted without details', () => {
    const h = setup([]), child = { querySelectorAll: name => name === 'video' ? [new Video()] : [] };
    h.doc.frames = [{ contentDocument: child }, { get contentDocument() { throw Error('SECRET: cross-origin'); } }, { contentDocument: null }];
    const result = clone(h.api.start()); assert.equal(result.inspectedDocuments, 2); assert.equal(result.blockedFrames, 2);
    assert.equal(result.videos.length, 1); assert(!JSON.stringify(result).includes('SECRET'));
});

test('frame scans have depth, document and frame-visit bounds even with cycles', () => {
    const h = setup([]), children = Array.from({ length: 40 }, () => ({ querySelectorAll: () => [] }));
    h.doc.frames = children.map(contentDocument => ({ contentDocument }));
    h.doc.frames.push({ contentDocument: h.doc });
    const result = h.api.start(); assert.equal(result.inspectedDocuments, 16); assert(result.truncated);
    h.api.stop(); let chain = { querySelectorAll: () => [] };
    for (let n = 0; n < 20; n++) { const child = chain; chain = { querySelectorAll: type => type === 'video' ? [] : [{ contentDocument: child }] }; }
    h.doc.frames = [{ contentDocument: chain }]; const depth = h.api.start(); assert.equal(depth.inspectedDocuments, 4); assert(depth.truncated);
});

test('numeric values are bounded or unknown and page error text cannot enter a report', () => {
    const video = new Video(); video.currentTime = NaN; video.playbackRate = Infinity;
    video.videoWidth = 131073; video.videoHeight = -1; video.readyState = 8; video.networkState = 3.5;
    video.paused = 'SECRET'; video.error = { code: 99, message: 'SECRET' };
    video.getVideoPlaybackQuality = () => ({ totalVideoFrames: Number.MAX_SAFE_INTEGER + 1, droppedVideoFrames: 'SECRET' });
    Object.defineProperty(video, 'seeking', { get() { throw Error('SECRET'); } });
    const result = clone(setup([video]).api.start()), observed = result.videos[0];
    for (const name of ['time', 'rate', 'width', 'height', 'readyState', 'networkState', 'paused', 'seeking', 'errorCode', 'frames', 'dropped']) assert.equal(observed[name], null, name);
    assert(!JSON.stringify(result).includes('SECRET')); checkSchema(result);
});

test('numeric HTML media error codes are recorded without interpreting them as DRM diagnosis', () => {
    const h = setup(); h.doc.videos[0].error = { code: 3, message: 'SECRET license text' }; h.api.start();
    h.doc.videos[0].emit('error'); const result = h.api.report(); assert.equal(result.events[0].video.errorCode, 3);
    assert(!JSON.stringify(result).includes('SECRET'));
});

test('manual stop removes all listeners/timers, retains evidence and does not read the page again', () => {
    const h = setup(); h.api.start(); h.doc.videos[0].emit('playing'); const queries = h.queryCount();
    const before = clone(h.api.stop('host-stop')); assert.equal(before.reason, 'host-stop'); assert.equal(before.running, false);
    assert.equal(h.queryCount(), queries); assert.equal(h.timers.size, 0); assert.equal(h.win.count(), 0); assert.equal(h.doc.videos[0].count(), 0);
    h.doc.videos[0].emit('error'); h.advance(200000); assert.deepEqual(clone(h.api.sample()), before);
    assert.equal(h.queryCount(), queries); assert.deepEqual(clone(h.api.stop()), before);
});

test('120-second expiry tears down even without a host poll', () => {
    const h = setup(); h.api.start(); h.advance(120001); const result = clone(h.api.report());
    assert.equal(result.running, false); assert.equal(result.reason, 'timeout'); assert.equal(result.elapsedMs, 120000);
    assert.equal(h.win.count(), 0); assert.equal(h.doc.videos[0].count(), 0); assert.equal(h.timers.size, 0);
});

test('a delayed expiry timer cannot keep a watch active beyond a polling/event deadline', () => {
    const h = setup(); h.api.start({ durationMs: 1000 }); h.time(1001); h.doc.videos[0].emit('playing');
    assert.equal(h.api.sample().reason, 'timeout'); assert.equal(h.api.sample().events.length, 0); assert.equal(h.timers.size, 0);
});

test('navigation and pagehide tear down; stale callbacks cannot stop the next run', () => {
    for (const type of ['pagehide', 'beforeunload', 'popstate', 'hashchange']) {
        const h = setup(); h.api.start(); const oldTimer = h.allTimers[0], oldLife = h.win.history.map(x => x.fn), oldMedia = h.doc.videos[0].history.map(x => x.fn);
        h.win.emit(type); assert.equal(h.api.report().running, false); assert.equal(h.win.count(), 0); assert.equal(h.doc.videos[0].count(), 0);
        h.api.start(); oldTimer(); oldLife.forEach(fn => fn()); oldMedia.forEach(fn => fn());
        assert.equal(h.api.sample().running, true); assert.equal(h.api.sample().events.length, 0);
    }
});

test('returned objects cannot mutate stored evidence', () => {
    const h = setup(); h.api.start(); h.doc.videos[0].emit('playing'); const result = h.api.sample();
    result.events[0].video.time = 999; result.videos[0].width = 999; result.events.push({ type: 'SECRET' });
    const fresh = h.api.sample(); assert.equal(fresh.events.length, 1); assert.equal(fresh.events[0].video.time, 12); assert.equal(fresh.videos[0].width, 1920);
});

test('unknown stop reason is normalized; reinjection preserves an existing run and restores its API', () => {
    const h = setup(); h.api.start(); const api = h.api; delete h.win.__tyPlaybackWatch;
    assert.equal(clone(vm.runInContext(source, h.context)).installed, true); assert.strictEqual(h.win.__tyPlaybackWatch, api);
    assert.equal(h.api.sample().running, true); assert.equal(h.timers.size, 1);
    const result = h.api.stop('SECRET'); assert.equal(result.reason, 'manual'); assert(!JSON.stringify(result).includes('SECRET'));
});

test('listener setup failure is bounded and tears down already registered lifecycle handlers', () => {
    const h = setup(); const add = h.win.addEventListener.bind(h.win);
    h.win.addEventListener = (type, fn, opts) => { if (type === 'popstate') throw Error('SECRET'); add(type, fn, opts); };
    const result = clone(h.api.start()); assert.equal(result.running, false); assert.equal(result.reason, 'unavailable');
    assert.equal(result.ok, false); assert.equal(h.win.count(), 0); assert.equal(h.timers.size, 0); assert(!JSON.stringify(result).includes('SECRET'));
});

test('nonmonotonic clock readings do not make elapsed time negative or decrease it', () => {
    const h = setup(); h.api.start(); h.time(500); assert.equal(h.api.sample().elapsedMs, 500);
    h.time(-1000); assert.equal(h.api.sample().elapsedMs, 500);
});

console.log('PASS: ' + passed + ' PlaybackWatch tests. Pure simulated DOM/timers only; no service playback, license, HDR, or device result is established.');
