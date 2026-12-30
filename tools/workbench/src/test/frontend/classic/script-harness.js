const fs = require('node:fs');
const path = require('node:path');
const { workbenchRoot, workbenchScriptPath } = require('./workbench-scripts.js');
const vm = require('node:vm');

const { FakeDocument, FakeElement, FakeTimerQueue, FakeWindow, createJQuery } = require('./browser-fakes.js');

function parseRequestData(data) {
    if (typeof data === 'string') {
        return new URLSearchParams(data);
    }
    if (data instanceof URLSearchParams) {
        return new URLSearchParams(data);
    }
    const params = new URLSearchParams();
    Object.entries(data || {}).forEach(([name, value]) => {
        params.set(name, value == null ? '' : String(value));
    });
    return params;
}

function createAjaxRequest(options) {
    const params = parseRequestData(options.data);
    const request = {
        aborted: false,
        completed: false,
        data: options.data,
        failed: false,
        failureArgs: null,
        options,
        params,
        failureHandlers: []
    };

    request.jqXHR = {
        fail(handler) {
            if (typeof handler === 'function') {
                if (request.failed) {
                    handler.apply(null, request.failureArgs);
                } else {
                    request.failureHandlers.push(handler);
                }
            }
            return request.jqXHR;
        },
        abort() {
            if (request.completed || request.aborted) {
                return;
            }
            request.aborted = true;
            request.failed = true;
            request.failureArgs = [request.jqXHR, 'abort'];
            if (typeof options.error === 'function') {
                options.error(request.jqXHR, 'abort');
            }
            request.failureHandlers.slice().forEach((handler) => handler.apply(null, request.failureArgs));
            if (typeof options.complete === 'function') {
                options.complete(request.jqXHR, 'abort');
            }
        }
    };

    request.resolve = (payload) => {
        if (request.completed || request.aborted) {
            return;
        }
        request.completed = true;
        if (typeof options.success === 'function') {
            options.success(payload, 'success', request.jqXHR);
        }
        if (typeof options.complete === 'function') {
            options.complete(request.jqXHR, 'success');
        }
    };

    request.reject = (textStatus, errorThrown) => {
        if (request.completed || request.aborted) {
            return;
        }
        request.completed = true;
        request.failed = true;
        request.failureArgs = [request.jqXHR, textStatus, errorThrown];
        if (typeof options.error === 'function') {
            options.error(request.jqXHR, textStatus, errorThrown);
        }
        request.failureHandlers.slice().forEach((handler) => handler.apply(null, request.failureArgs));
        if (typeof options.complete === 'function') {
            options.complete(request.jqXHR, textStatus);
        }
    };

    request.status = (code) => {
        if (request.completed || request.aborted) {
            return;
        }
        const handler = options.statusCode && options.statusCode[code];
        if (typeof handler === 'function') {
            handler();
        }
        request.completed = true;
        if (typeof options.complete === 'function') {
            options.complete(request.jqXHR, 'error');
        }
    };

    return request;
}

function createScriptHarness(options = {}) {
    const timers = new FakeTimerQueue();
    const document = new FakeDocument(options.href);
    const loadCallbacks = [];
    const ajaxRequests = [];
    const alerts = [];
    const confirms = [];
    const openedWindows = [];
    const windowEventHandlers = new Map();
    const confirmResponses = Array.from(options.confirmResponses || []);
    const generatedRequestIds = Array.from(options.serverRequestIds || []);
    let generatedRequestIndex = 0;

    function registerElement(tagName, elementOptions) {
        return document.register(new FakeElement(document, tagName, elementOptions));
    }

    function getNextConfirmResponse() {
        if (!confirmResponses.length) {
            return true;
        }
        return confirmResponses.shift();
    }

    // With confirmResponses, confirmation dialogs (workbench.confirmDialog, M6.2) are answered like
    // window.confirm(): their text is recorded in confirms and the next response clicks confirm or Cancel.
    if (options.confirmResponses) {
        const createElement = document.createElement.bind(document);
        document.createElement = (tagName) => {
            const element = createElement(tagName);
            if (String(tagName).toLowerCase() === 'dialog') {
                const showModal = element.showModal.bind(element);
                element.showModal = () => {
                    showModal();
                    confirms.push(element.textContent);
                    const answer = getNextConfirmResponse();
                    Promise.resolve().then(() => {
                        const typed = element.querySelectorAll('input').filter((input) =>
                            input.getAttribute('data-workbench-confirm-text') !== null)[0];
                        if (answer && typed) {
                            typed.value = typed.getAttribute('data-workbench-confirm-text');
                            typed.trigger('input');
                        }
                        const buttons = element.querySelectorAll('button');
                        (answer ? buttons[buttons.length - 1] : buttons[0]).click();
                    });
                };
            }
            return element;
        };
    }

    function defaultAjaxHandler(ajaxOptions) {
        const request = createAjaxRequest(ajaxOptions);
        ajaxRequests.push(request);
        return request.jqXHR;
    }

    const ajaxHandler = options.ajaxHandler || defaultAjaxHandler;
    const $ = createJQuery(document, (ajaxOptions) => ajaxHandler(ajaxOptions, { ajaxRequests, createAjaxRequest }));

    const workbench = Object.assign({
        addLoad(callback) {
            loadCallbacks.push(callback);
        },
        getCookie(name) {
            const cookies = document.cookie.split(';');
            for (const cookie of cookies) {
                const eq = cookie.indexOf('=');
                if (name === cookie.substring(0, eq).trim()) {
                    return decodeURIComponent(cookie.substring(eq + 1).replace(/\+/g, '%20'));
                }
            }
            return '';
        },
        getQueryStringElements() {
            const href = document.location.href;
            const query = href.includes('?') ? href.substring(href.indexOf('?') + 1) : '';
            return query ? query.split('&') : [''];
        },
        paging: {},
        queryCancelPolicy: undefined,
        yasqeHelper: {
            setupCompleters() {
            },
            enableToolbarKeyboard() {
            },
            showEmptyHint() {
            },
            insertExampleOnTwoSpaces() {
            }
        }
    }, options.workbench || {});

    const defaultWindow = {
        clearTimeout: (id) => timers.clearTimeout(id),
        confirm(message) {
            confirms.push(message);
            return getNextConfirmResponse();
        },
        atob(value) {
            return Buffer.from(String(value), 'base64').toString('utf8');
        },
        btoa(value) {
            return Buffer.from(String(value), 'utf8').toString('base64');
        },
        crypto: {
            randomUUID() {
                if (generatedRequestIndex < generatedRequestIds.length) {
                    const requestId = generatedRequestIds[generatedRequestIndex];
                    generatedRequestIndex += 1;
                    return requestId;
                }
                generatedRequestIndex += 1;
                return `request-${generatedRequestIndex}`;
            }
        },
        getComputedStyle(element) {
            const style = element && element.style ? element.style : {};
            return Object.assign({
                opacity: style.opacity || '1',
                transform: style.transform || 'none',
                direction: style.direction || 'ltr'
            }, style);
        },
        document,
        location: document.location,
        localStorage: {
            removeItem() {
            }
        },
        msCrypto: undefined,
        requestAnimationFrame(callback) {
            callback();
        },
        scrollBy() {
        },
        stop() {
        },
        sessionStorage: {
            removeItem() {
            }
        },
        setTimeout: (callback, delay) => timers.setTimeout(callback, delay)
    };
    defaultWindow.addEventListener = (type, handler) => {
        if (!windowEventHandlers.has(type)) {
            windowEventHandlers.set(type, []);
        }
        windowEventHandlers.get(type).push(handler);
    };
    defaultWindow.removeEventListener = (type, handler) => {
        if (!windowEventHandlers.has(type)) {
            return;
        }
        if (!handler) {
            windowEventHandlers.delete(type);
            return;
        }
        windowEventHandlers.set(type, windowEventHandlers.get(type).filter((candidate) => candidate !== handler));
    };
    defaultWindow.listenerCount = (type) => (windowEventHandlers.get(type) || []).length;
    defaultWindow.listenerCounts = () => {
        const counts = {};
        windowEventHandlers.forEach((handlers, type) => {
            if (handlers.length) {
                counts[type] = handlers.length;
            }
        });
        return counts;
    };
    defaultWindow.dispatchEvent = (event) => {
        const normalizedEvent = typeof event === 'string'
            ? { type: event }
            : Object.assign({}, event);
        const handlers = windowEventHandlers.get(normalizedEvent.type) || [];
        handlers.slice().forEach((handler) => handler.call(window, normalizedEvent));
        const propertyHandler = window['on' + normalizedEvent.type];
        if (typeof propertyHandler === 'function') {
            propertyHandler.call(window, normalizedEvent);
        }
        return true;
    };
    defaultWindow.trigger = (type, event = {}) => defaultWindow.dispatchEvent(Object.assign({ type }, event));
    defaultWindow.open = (url, name) => {
        const resultWindow = new FakeWindow(name, url || 'about:blank');
        openedWindows.push(resultWindow);
        return resultWindow;
    };
    const window = Object.assign(defaultWindow, options.window || {});
    if (typeof window.addEventListener !== 'function') {
        window.addEventListener = defaultWindow.addEventListener;
    }
    if (typeof window.removeEventListener !== 'function') {
        window.removeEventListener = defaultWindow.removeEventListener;
    }
    if (typeof window.dispatchEvent !== 'function') {
        window.dispatchEvent = defaultWindow.dispatchEvent;
    }
    if (typeof window.trigger !== 'function') {
        window.trigger = defaultWindow.trigger;
    }
    if (typeof window.open !== 'function') {
        window.open = defaultWindow.open;
    }
    window.window = window;

    const context = vm.createContext(Object.assign({
        $,
        Blob: function Blob() {
        },
        Date: class extends Date {
            static now() {
                return timers.now;
            }
        },
        URL,
        URLSearchParams,
        Viz: undefined,
        YASQE: {
            defaults: {},
            Autocompleters: {
                prefixes: {
                    appendPrefixIfNeeded() {
                    },
                    isValidCompletionPosition() {
                        return true;
                    },
                    preprocessPrefixTokenForCompletion(yasqe, token) {
                        return token;
                    }
                }
            },
            fromTextArea() {
                return null;
            },
            registerAutocompleter() {
            },
            storeQuery() {
            }
        },
        alert(message) {
            alerts.push(message);
        },
        confirm(message) {
            return window.confirm(message);
        },
        console,
        document,
        jQuery: $,
        setTimeout: window.setTimeout,
        clearTimeout: window.clearTimeout,
        window,
        workbench
    }, options.globals || {}));
    context.globalThis = context;
    context.self = window;
    context.window.URL = context.URL;
    context.window.atob = context.window.atob || context.atob;
    context.window.btoa = context.window.btoa || context.btoa;

    function runScript(relativePath) {
        const absolutePath = relativePath.startsWith('scripts/')
            ? workbenchScriptPath(relativePath)
            : path.resolve(workbenchRoot, relativePath);
        const source = fs.readFileSync(absolutePath, 'utf8');
        vm.runInContext(source, context, { filename: absolutePath });
    }

    function runLoadHandlers() {
        loadCallbacks.splice(0).forEach((callback) => callback());
        if (typeof window.onload === 'function') {
            window.onload();
        }
    }

    function requireElement(id) {
        const element = document.getElementById(id);
        if (!element) {
            throw new Error(`Unknown element: ${id}`);
        }
        return element;
    }

    return {
        $, ajaxRequests, alerts, confirms, context, document, openedWindows, registerElement, runScript, runLoadHandlers, timers, window, workbench,
        advanceTimers(ms) {
            timers.advance(ms);
        },
        click(id) {
            requireElement(id).click();
        },
        getAttribute(id, name) {
            return requireElement(id).getAttribute(name);
        },
        getHtml(id) {
            return requireElement(id).innerHTML;
        },
        getProperty(id, name) {
            return requireElement(id)[name];
        },
        getText(id) {
            return requireElement(id).textContent;
        },
        hasClass(id, className) {
            return requireElement(id).classList.contains(className);
        },
        setChecked(id, value) {
            const element = requireElement(id);
            element.checked = !!value;
            element.trigger('change');
        },
        setValue(id, value) {
            const element = requireElement(id);
            element.value = value;
            element.trigger('change');
        },
        emitResultMessage(resultWindow, data, origin) {
            window.dispatchEvent({
                type: 'message',
                source: resultWindow,
                origin: origin || document.location.origin,
                data
            });
        }
    };
}

module.exports = {
    createAjaxRequest,
    createScriptHarness,
    parseRequestData
};
