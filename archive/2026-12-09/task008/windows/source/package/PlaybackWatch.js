(function () {
    'use strict';
    // Passive, explicitly started observation. Never requests media/license data,
    // reads a URL/DOM id/text, hooks EME, or changes playback or browser settings.
    // A page can falsify JavaScript results: hosts must validate this fixed schema
    // and must not treat it as independent proof of a license or physical HDR.
    const KEY = Symbol.for('ty.playback.watch.v1');
    try { if (window[KEY]) {
        Object.defineProperty(window, '__tyPlaybackWatch', { value: window[KEY], configurable: true });
        return { schema: 1, installed: true };
    } } catch (_) { return { schema: 1, installed: false }; }
    const TYPES = ['encrypted', 'waitingforkey', 'error', 'loadedmetadata', 'playing',
        'waiting', 'stalled', 'emptied', 'loadstart', 'ended', 'pause', 'abort'];
    const STOP_REASONS = ['manual', 'navigation', 'pagehide', 'timeout', 'host-stop'];
    const DEFAULTS = { durationMs: 120000, maxVideos: 8, maxEvents: 128 };
    let options = { ...DEFAULTS }, running = false, reason = 'idle', began = 0,
        elapsed = 0, timer = null, records = [], known = new WeakMap(), events = [],
        inspectedDocuments = 0, blockedFrames = 0, truncated = false, droppedEvents = 0, generation = 0;
    const life = [];
    function clock() {
        try { const n = performance.now(); return Number.isFinite(n) ? n : 0; } catch (_) { return 0; }
    }
    function tick() {
        if (running) elapsed = Math.min(options.durationMs, Math.max(elapsed, clock() - began, 0));
        return elapsed;
    }
    function number(get, min, max, integer = false) {
        try { const n = get(); return typeof n === 'number' && Number.isFinite(n) &&
            n >= min && n <= max && (!integer || Number.isInteger(n)) ? n : null; } catch (_) { return null; }
    }
    function boolean(get) {
        try { const value = get(); return typeof value === 'boolean' ? value : null; } catch (_) { return null; }
    }
    function present(el) { try { return el.isConnected === true; } catch (_) { return false; } }
    function snapshot(record) {
        const el = record.element;
        if (!el) return { ...record.last, present: false };
        let quality = null;
        try { if (typeof el.getVideoPlaybackQuality === 'function') quality = el.getVideoPlaybackQuality(); } catch (_) {}
        return { slot: record.slot, present: present(el),
            time: number(() => el.currentTime, 0, 1e12), rate: number(() => el.playbackRate, -16, 16),
            width: number(() => el.videoWidth, 0, 131072, true), height: number(() => el.videoHeight, 0, 131072, true),
            paused: boolean(() => el.paused), seeking: boolean(() => el.seeking), ended: boolean(() => el.ended),
            readyState: number(() => el.readyState, 0, 4, true), networkState: number(() => el.networkState, 0, 3, true),
            frames: number(() => quality && quality.totalVideoFrames, 0, Number.MAX_SAFE_INTEGER, true),
            dropped: number(() => quality && quality.droppedVideoFrames, 0, Number.MAX_SAFE_INTEGER, true),
            mediaKeysAttached: boolean(() => !!el.mediaKeys), errorCode: number(() => el.error && el.error.code, 1, 4, true) };
    }
    function detach(record) {
        if (record.element) for (const [type, listener] of record.listeners) {
            try { record.element.removeEventListener(type, listener); } catch (_) {}
        }
        record.listeners = [];
        record.element = null;
        if (record.last) record.last = { ...record.last, present: false };
    }
    function attach(record, el) {
        if (record.element === el) return;
        record.element = el;
        record.listeners = [];
        record.last = snapshot(record);
        for (const type of TYPES) {
            // Do not inspect the event object (including encrypted initData).
            const listener = () => {
                if (!running || record.element !== el) return;
                if (tick() >= options.durationMs) { finish('timeout'); return; }
                if (!present(el)) { detach(record); return; }
                if (events.length >= options.maxEvents) {
                    droppedEvents = Math.min(1000000, droppedEvents + 1); truncated = true; return;
                }
                record.last = snapshot(record);
                events.push({ type, elapsedMs: elapsed, video: { ...record.last } });
            };
            try { el.addEventListener(type, listener, { passive: true }); record.listeners.push([type, listener]); }
            catch (_) { truncated = true; }
        }
    }
    function scan() {
        const seen = new Set(), visited = new Set();
        let docs = 0, inaccessible = 0, frameVisits = 0;
        function inspect(doc, depth) {
            if (!doc || visited.has(doc)) return;
            if (docs >= 16) { truncated = true; return; }
            visited.add(doc); docs++;
            try {
                const videos = doc.querySelectorAll('video');
                // Only 8 lifetime slots; never enumerate an unbounded node list.
                const count = Math.min(videos.length, 9);
                if (videos.length > 8) truncated = true;
                for (let i = 0; i < count; i++) {
                    const el = videos[i];
                    if (!present(el)) continue;
                    let record = known.get(el);
                    if (!record) {
                        if (records.length >= options.maxVideos) { truncated = true; continue; }
                        record = { slot: records.length + 1, element: null, listeners: [], last: null };
                        known.set(el, record); records.push(record);
                    }
                    attach(record, el); record.last = snapshot(record); seen.add(record);
                }
                const frames = doc.querySelectorAll('iframe,frame');
                for (let i = 0; i < frames.length; i++) {
                    if (depth >= 3 || frameVisits >= 32) { truncated = true; break; }
                    frameVisits++;
                    try { const child = frames[i].contentDocument; if (child) inspect(child, depth + 1); else inaccessible++; }
                    catch (_) { inaccessible++; }
                }
            } catch (_) { truncated = true; }
        }
        inspect(document, 0);
        for (const record of records) if (!seen.has(record)) detach(record);
        inspectedDocuments = docs; blockedFrames = Math.min(32, inaccessible);
    }
    function output(ok = reason !== 'unavailable', override = null) {
        return { schema: 1, ok, running, reason: override || reason, elapsedMs: elapsed,
            durationMs: options.durationMs, maxVideos: options.maxVideos, maxEvents: options.maxEvents,
            inspectedDocuments, blockedFrames, truncated, droppedEvents,
            videos: records.map(record => ({ ...record.last })),
            events: events.map(event => ({ type: event.type, elapsedMs: event.elapsedMs, video: { ...event.video } })) };
    }
    function finish(why) {
        if (!running) return output();
        tick();
        // Keep the last observed media state. Teardown must not query unloading
        // pages or turn a stop operation into another page observation.
        running = false; reason = why;
        if (timer !== null) { try { clearTimeout(timer); } catch (_) {} timer = null; }
        for (const [type, listener] of life) { try { window.removeEventListener(type, listener); } catch (_) {} }
        life.length = 0;
        for (const record of records) {
            const last = record.last;
            detach(record);
            record.last = last; // present means last observed, not presence after stop.
        }
        return output();
    }
    function validate(value) {
        if (value === undefined) return { ...DEFAULTS };
        if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
        try {
            const result = { ...DEFAULTS };
            for (const key of Reflect.ownKeys(value)) {
                if (typeof key !== 'string' || !Object.prototype.hasOwnProperty.call(DEFAULTS, key)) return null;
                const descriptor = Object.getOwnPropertyDescriptor(value, key);
                if (!descriptor || !Object.prototype.hasOwnProperty.call(descriptor, 'value')) return null;
                const n = descriptor.value, limit = key === 'durationMs' ? 120000 : key === 'maxVideos' ? 8 : 128;
                if (!Number.isInteger(n) || n < (key === 'durationMs' ? 1000 : 1) || n > limit) return null;
                result[key] = n;
            }
            return result;
        } catch (_) { return null; }
    }
    function sample() {
        if (!running) return output();
        if (tick() >= options.durationMs) return finish('timeout');
        scan(); reason = 'sample'; return output();
    }
    const api = Object.freeze({
        start(value) {
            const next = validate(value);
            if (!next) return output(false, 'invalid-options');
            if (running) return output(false, 'already-running');
            options = next; records = []; known = new WeakMap(); events = [];
            inspectedDocuments = 0; blockedFrames = 0; truncated = false; droppedEvents = 0;
            began = clock(); elapsed = 0; running = true; reason = 'started';
            const owner = ++generation;
            try {
                for (const [type, why] of [['pagehide', 'pagehide'], ['beforeunload', 'navigation'], ['popstate', 'navigation'], ['hashchange', 'navigation']]) {
                    const listener = () => { if (generation === owner) finish(why); };
                    window.addEventListener(type, listener, { passive: true }); life.push([type, listener]);
                }
                timer = setTimeout(() => { if (generation === owner) finish('timeout'); }, options.durationMs);
                scan();
                return output();
            } catch (_) { return finish('unavailable'); }
        },
        sample,
        report: sample,
        stop(value = 'manual') { return finish(STOP_REASONS.includes(value) ? value : 'manual'); }
    });
    try {
        Object.defineProperty(window, KEY, { value: api });
        Object.defineProperty(window, '__tyPlaybackWatch', { value: api, configurable: true });
        return { schema: 1, installed: true };
    } catch (_) { return { schema: 1, installed: false }; }
})();
