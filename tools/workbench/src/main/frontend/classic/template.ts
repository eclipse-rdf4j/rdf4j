// WARNING: Do not edit the *.js version of this file. Instead, always edit the
// corresponding *.ts source in the ts subfolder, and then invoke the
// compileTypescript.sh bash script to generate new *.js and *.js.map files.

namespace workbench {

    export interface DetailDisclosureOptions {
        id?: string;
        toggleId: string;
        panelId: string;
        label: string;
        accessibleName?: string;
        ownerClass?: string;
        toggleClass?: string;
        panelClass?: string;
        contentClass?: string;
        panelRole?: string;
        expanded?: boolean;
        toggleHidden?: boolean;
        hidden?: boolean;
        /** Optional icon template shown before the toggle label. */
        icon?: any;
    }

    export interface DetailDisclosureElements {
        owner: HTMLElement;
        toggle: HTMLButtonElement;
        panel: HTMLElement;
        content: HTMLElement;
    }

    /** Shared settings/action disclosure markup and controller entry point. */
    export namespace detailDisclosure {
        var chevronPath = 'm6 9 6 6 6-6';

        function classes(base: string, extra: string): string {
            return extra ? base + ' ' + extra : base;
        }

        function renderToggle(html: any, options: DetailDisclosureOptions): any {
            var expanded = !!options.expanded;
            return html`<button id=${options.toggleId} type="button"
                    class=${classes('workbench-disclosure__toggle', options.toggleClass || '')}
                    aria-controls=${options.panelId} aria-expanded=${expanded ? 'true' : 'false'}
                    aria-label=${options.accessibleName || options.label} ?hidden=${!!options.toggleHidden}>
                    ${options.icon || ''}<span class="workbench-disclosure__toggle-label">${options.label}</span>
                    <svg class="workbench-action-icon workbench-action-icon--chevron workbench-disclosure-chevron"
                        data-workbench-icon="chevron" viewBox="0 0 24 24" width="16" height="16"
                        focusable="false" aria-hidden="true"><path d=${chevronPath}></path></svg>
                </button>`;
        }

        function renderPanel(html: any, options: DetailDisclosureOptions, content: any): any {
            return html`<div id=${options.panelId}
                    class=${classes('workbench-disclosure__panel', options.panelClass || '')}
                    role=${options.panelRole || 'region'} aria-labelledby=${options.toggleId}
                    ?hidden=${!options.expanded}>
                    <div class=${classes('workbench-disclosure__content', options.contentClass || '')}>${content}</div>
                </div>`;
        }

        function renderOwner(html: any, options: DetailDisclosureOptions, content: any): any {
            return html`<div id=${options.id || ''}
                    class=${classes('workbench-disclosure', options.ownerClass || '')}
                    data-workbench-detail-disclosure="true" ?hidden=${!!options.hidden}>${content}</div>`;
        }

        export function render(html: any, options: DetailDisclosureOptions, content: any): any {
            return renderOwner(html, options,
                html`${renderToggle(html, options)}${renderPanel(html, options, content)}`);
        }

        /** Keep triggers in their action group and associated panels in a shared full-width track. */
        export function renderSeparated(html: any, options: DetailDisclosureOptions,
                                        content: any): { owner: any; panel: any } {
            return {
                owner: renderOwner(html, options, renderToggle(html, options)),
                panel: renderPanel(html, options, content)
            };
        }

        export function create(doc: any, options: DetailDisclosureOptions): DetailDisclosureElements {
            var owner: HTMLElement = doc.createElement('div');
            owner.className = classes('workbench-disclosure', options.ownerClass || '');
            owner.setAttribute('data-workbench-detail-disclosure', 'true');
            owner.hidden = !!options.hidden;
            if (options.id) {
                owner.id = options.id;
            }

            var toggle: HTMLButtonElement = doc.createElement('button');
            toggle.type = 'button';
            toggle.id = options.toggleId;
            toggle.className = classes('workbench-disclosure__toggle', options.toggleClass || '');
            toggle.hidden = !!options.toggleHidden;
            toggle.setAttribute('aria-controls', options.panelId);
            toggle.setAttribute('aria-expanded', options.expanded ? 'true' : 'false');
            toggle.setAttribute('aria-label', options.accessibleName || options.label);
            var label: HTMLElement = doc.createElement('span');
            label.className = 'workbench-disclosure__toggle-label';
            label.textContent = options.label;
            toggle.appendChild(label);

            var namespace = 'http://www.w3.org/2000/svg';
            var chevron = doc.createElementNS(namespace, 'svg');
            chevron.setAttribute('class', 'workbench-action-icon workbench-action-icon--chevron workbench-disclosure-chevron');
            chevron.setAttribute('data-workbench-icon', 'chevron');
            chevron.setAttribute('viewBox', '0 0 24 24');
            chevron.setAttribute('width', '16');
            chevron.setAttribute('height', '16');
            chevron.setAttribute('focusable', 'false');
            chevron.setAttribute('aria-hidden', 'true');
            var path = doc.createElementNS(namespace, 'path');
            path.setAttribute('d', chevronPath);
            chevron.appendChild(path);
            toggle.appendChild(chevron);
            owner.appendChild(toggle);

            var panel: HTMLElement = doc.createElement('div');
            panel.id = options.panelId;
            panel.className = classes('workbench-disclosure__panel', options.panelClass || '');
            panel.setAttribute('role', options.panelRole || 'region');
            panel.setAttribute('aria-labelledby', options.toggleId);
            panel.hidden = !options.expanded;
            owner.appendChild(panel);

            var panelContent: HTMLElement = doc.createElement('div');
            panelContent.className = classes('workbench-disclosure__content', options.contentClass || '');
            panel.appendChild(panelContent);
            return { owner: owner, toggle: toggle, panel: panel, content: panelContent };
        }

        export function bind(toggle: HTMLButtonElement, panel: HTMLElement,
                            owner?: HTMLElement): () => void {
            if (!toggle || !panel || toggle.getAttribute('data-workbench-bound') === 'true') {
                return function() {};
            }
            toggle.setAttribute('data-workbench-bound', 'true');
            var disclosureOwner = owner || toggle.parentElement;
            var initiallyExpanded = toggle.getAttribute('aria-expanded') === 'true';
            workbench.setDisclosureExpanded(toggle, panel, disclosureOwner, initiallyExpanded, false);
            var onClick = function() {
                workbench.setDisclosureExpanded(toggle, panel, disclosureOwner,
                    toggle.getAttribute('aria-expanded') !== 'true', true);
            };
            toggle.addEventListener('click', onClick, false);
            var disposed = false;
            return function() {
                if (disposed) {
                    return;
                }
                disposed = true;
                toggle.removeEventListener('click', onClick, false);
                toggle.removeAttribute('data-workbench-bound');
                workbench.releaseDisclosure(toggle, panel, disclosureOwner);
            };
        }

        export function bindOwner(owner: HTMLElement): () => void {
            if (!owner) {
                return function() {};
            }
            var toggle = <HTMLButtonElement>owner.querySelector('.workbench-disclosure__toggle');
            var panelId = toggle ? toggle.getAttribute('aria-controls') : null;
            var panel = panelId && owner.ownerDocument ? owner.ownerDocument.getElementById(panelId) : null;
            return bind(toggle, panel, owner);
        }

        /** Bind every disclosure under root; the returned function releases the ones this call bound. */
        export function bindAll(root?: any): () => void {
            var scope = root || document;
            if (!scope || !scope.querySelectorAll) {
                return function() {};
            }
            var owners = scope.querySelectorAll('[data-workbench-detail-disclosure="true"]');
            var disposers: (() => void)[] = [];
            for (var i = 0; i < owners.length; i++) {
                disposers.push(bindOwner(<HTMLElement>owners[i]));
            }
            return function() {
                for (var j = 0; j < disposers.length; j++) {
                    disposers[j]();
                }
            };
        }
    }

    /** Number formatting shared by the Workbench pages. */
    export namespace format {
        /**
         * Formats an integer (number or digit string) with Intl.NumberFormat for the given locale
         * (the browser locale when omitted); any other value is returned unchanged as text.
         */
        export function count(value: any, locale?: string): string {
            if (value === null || typeof value === 'undefined') {
                return '';
            }
            var text = String(value);
            var trimmed = text.trim();
            if (!/^-?\d+$/.test(trimmed)) {
                return text;
            }
            var number = Number(trimmed);
            if (!isFinite(number) || Math.abs(number) > 9007199254740991) {
                return text;
            }
            return new Intl.NumberFormat(locale).format(number);
        }

        /** A running time such as '1.5 s', or '2 min 05 s' from a minute on. */
        export function elapsed(milliseconds: number): string {
            var time = Math.max(0, milliseconds);
            if (time < 60000) {
                return (Math.floor(time / 100) / 10).toFixed(1) + ' s';
            }
            var seconds = Math.floor(time / 1000);
            return Math.floor(seconds / 60) + ' min ' + ('0' + (seconds % 60)).slice(-2) + ' s';
        }
    }

    export interface PopoverOptions {
        /** Called every time the panel opens (for example to load its content lazily). */
        onOpen?: (panel: HTMLElement) => void;
    }

    /**
     * Anchored popover panels opened by a button (the context bar switchers). Only one popover is
     * open at a time; Escape or a click outside closes it and Escape returns focus to its button.
     */
    /** Accessible tabs: one selected tab in the Tab order, arrow keys move between tabs, panels follow. */
    export namespace tabs {
        function tabsOf(tablist: HTMLElement): HTMLElement[] {
            return Array.prototype.slice.call(tablist.querySelectorAll('[role="tab"]'))
                .filter(function(tab: HTMLElement) {
                    return !tab.hidden;
                });
        }

        /** Select a tab, show its panel and hide the panels of the other tabs in the same list. */
        export function select(tab: HTMLElement, focus?: boolean): void {
            var tablist = tab && tab.closest ? tab.closest('[role="tablist"]') : null;
            if (!tablist) {
                return;
            }
            var doc = tab.ownerDocument;
            Array.prototype.slice.call(tablist.querySelectorAll('[role="tab"]')).forEach(function(other: HTMLElement) {
                var selected = other === tab;
                other.setAttribute('aria-selected', selected ? 'true' : 'false');
                other.tabIndex = selected ? 0 : -1;
                var panel = doc.getElementById(other.getAttribute('aria-controls') || '');
                if (panel) {
                    panel.hidden = !selected;
                }
            });
            if (focus) {
                tab.focus();
            }
        }

        export function bind(tablist: HTMLElement): void {
            if (!tablist || tablist.getAttribute('data-workbench-tabs') === 'bound') {
                return;
            }
            tablist.setAttribute('data-workbench-tabs', 'bound');
            tablist.addEventListener('click', function(event: Event) {
                var tab = <HTMLElement>(<HTMLElement>event.target).closest('[role="tab"]');
                if (tab && tablist.contains(tab)) {
                    select(tab);
                }
            });
            tablist.addEventListener('keydown', function(event: KeyboardEvent) {
                var available = tabsOf(tablist);
                var current = available.indexOf(<HTMLElement>(<HTMLElement>event.target).closest('[role="tab"]'));
                if (current < 0) {
                    return;
                }
                var next = -1;
                if (event.key === 'ArrowRight') {
                    next = (current + 1) % available.length;
                } else if (event.key === 'ArrowLeft') {
                    next = (current - 1 + available.length) % available.length;
                } else if (event.key === 'Home') {
                    next = 0;
                } else if (event.key === 'End') {
                    next = available.length - 1;
                }
                if (next < 0) {
                    return;
                }
                event.preventDefault();
                select(available[next], true);
            });
        }
    }

    export interface ConfirmDialogOptions {
        title: string;
        /** Text, or a Lit template rendered with the page's Lit runtime. */
        body: any;
        confirmLabel: string;
        danger?: boolean;
        /** When set, the confirm button stays disabled until this exact text is typed. */
        requireText?: string;
        /** Label of the typed confirmation; "Type <requireText> to confirm" when omitted. */
        requireLabel?: string;
    }

    /**
     * A modal confirmation (M6.2): a native dialog with a title, a body, an optional typed confirmation,
     * Cancel (focused first) and the confirm button. Escape and Cancel resolve false; only confirming resolves true.
     * Closing it returns focus to the control that opened it.
     */
    export namespace confirmDialog {
        var counter = 0;

        /**
         * The control the pointer pressed last, until a key is pressed. Safari gives a button no focus when it is
         * clicked; focus then lands on the page around it (the outlet), so the press is how a dialog finds its opener.
         */
        var pressedControl: HTMLElement = null;

        /** The form control or link at or around a node; for a node inside a label, the label's control. */
        function controlAt(node: any): HTMLElement {
            if (!node || typeof node.closest !== 'function') {
                return null;
            }
            try {
                var control = <HTMLElement>node.closest('a, button, input, select, textarea, summary');
                if (control) {
                    return control;
                }
                var label = <HTMLLabelElement>node.closest('label');
                return label && label.control ? label.control : null;
            } catch (error) {
                return null;
            }
        }

        // On the window, so the page's own document listeners stay as they are; capturing sees every press first.
        if (typeof window !== 'undefined' && window && typeof window.addEventListener === 'function'
                && !(<any>window).__workbenchConfirmPressTracking) {
            (<any>window).__workbenchConfirmPressTracking = true;
            window.addEventListener('pointerdown', function(event: Event) {
                pressedControl = controlAt(event.target);
            }, true);
            window.addEventListener('keydown', function() {
                pressedControl = null;
            }, true);
        }

        /**
         * The element focus returns to when the dialog closes: the focused control, else the control just pressed
         * (Safari), else whatever has focus.
         */
        function opener(doc: Document): HTMLElement {
            var active = <HTMLElement>doc.activeElement;
            var pressed = pressedControl;
            pressedControl = null;
            if (active && active !== doc.body && controlAt(active) === active) {
                return active;
            }
            if (pressed && pressed.isConnected !== false) {
                return pressed;
            }
            return active && active !== doc.body ? active : null;
        }

        /** Focus the opener again if it is still on the page and can take focus. */
        function restoreFocus(target: HTMLElement): void {
            if (!target || typeof target.focus !== 'function' || target.isConnected === false
                    || (<any>target).disabled) {
                return;
            }
            try {
                target.focus({ preventScroll: true });
            } catch (error) {
                target.focus();
            }
        }

        function renderBody(container: HTMLElement, body: any): void {
            var lit = (<any>window).RDF4JLitHTML;
            if (body && typeof body === 'object' && lit && typeof lit.render === 'function') {
                lit.render(body, container);
            } else {
                var paragraph = container.ownerDocument.createElement('p');
                paragraph.textContent = body === null || body === undefined ? '' : String(body);
                container.appendChild(paragraph);
            }
        }

        function button(doc: Document, className: string, label: string): HTMLButtonElement {
            var element = <HTMLButtonElement>doc.createElement('button');
            element.type = 'button';
            element.className = className;
            element.textContent = label;
            return element;
        }

        export function open(options: ConfirmDialogOptions): Promise<boolean> {
            var doc = document;
            var returnFocusTo = opener(doc);
            var id = 'workbench-confirm-' + (++counter);
            var dialog = <any>doc.createElement('dialog');
            dialog.className = 'workbench-dialog';
            dialog.setAttribute('aria-labelledby', id + '-title');
            dialog.setAttribute('aria-describedby', id + '-body');
            var title = doc.createElement('h2');
            title.id = id + '-title';
            title.className = 'workbench-dialog__title';
            title.textContent = options.title;
            var body = doc.createElement('div');
            body.id = id + '-body';
            body.className = 'workbench-dialog__body';
            dialog.appendChild(title);
            dialog.appendChild(body);
            renderBody(body, options.body);
            var input: HTMLInputElement = null;
            if (options.requireText) {
                var field = doc.createElement('div');
                field.className = 'workbench-field workbench-dialog__field';
                var label = doc.createElement('label');
                label.setAttribute('for', id + '-input');
                label.textContent = options.requireLabel || 'Type ' + options.requireText + ' to confirm';
                input = <HTMLInputElement>doc.createElement('input');
                input.id = id + '-input';
                input.type = 'text';
                input.setAttribute('autocomplete', 'off');
                input.setAttribute('spellcheck', 'false');
                input.setAttribute('data-workbench-confirm-text', options.requireText);
                field.appendChild(label);
                field.appendChild(input);
                dialog.appendChild(field);
            }
            var actions = doc.createElement('div');
            actions.className = 'workbench-dialog__actions';
            var cancel = button(doc, 'workbench-action workbench-action--secondary', 'Cancel');
            var confirm = button(doc, 'workbench-action ' + (options.danger ? 'workbench-action--danger' : 'workbench-action--primary'),
                options.confirmLabel);
            actions.appendChild(cancel);
            actions.appendChild(confirm);
            dialog.appendChild(actions);
            var sync = function() {
                confirm.disabled = !!input && input.value !== options.requireText;
            };
            sync();
            return new Promise<boolean>(function(resolve) {
                var confirmed = false;
                if (input) {
                    input.addEventListener('input', sync);
                    input.addEventListener('keydown', function(event: KeyboardEvent) {
                        if (event.key === 'Enter') {
                            event.preventDefault();
                            confirm.click();
                        }
                    });
                }
                cancel.addEventListener('click', function() {
                    dialog.close();
                });
                confirm.addEventListener('click', function() {
                    if (!confirm.disabled) {
                        confirmed = true;
                        dialog.close();
                    }
                });
                dialog.addEventListener('close', function() {
                    if (dialog.parentNode) {
                        dialog.parentNode.removeChild(dialog);
                    }
                    // Before resolving: what the answer starts (a submission, a new page) can move focus on from there.
                    restoreFocus(returnFocusTo);
                    resolve(confirmed);
                });
                doc.body.appendChild(dialog);
                dialog.showModal();
                cancel.focus();
            });
        }

        export interface Choice {
            value: string;
            label: string;
            /** What choosing it does, under its label. */
            detail?: string;
        }

        /**
         * A modal choice between a few answers, each a button with its label and what it does, then Cancel. Resolves
         * the value chosen, or null for Cancel and Escape. Closing it returns focus to the control that opened it.
         */
        export function choose(options: { title: string; body: any; choices: Choice[] }): Promise<string> {
            var doc = document;
            var returnFocusTo = opener(doc);
            var id = 'workbench-confirm-' + (++counter);
            var dialog = <any>doc.createElement('dialog');
            dialog.className = 'workbench-dialog workbench-dialog--choice';
            dialog.setAttribute('aria-labelledby', id + '-title');
            dialog.setAttribute('aria-describedby', id + '-body');
            var title = doc.createElement('h2');
            title.id = id + '-title';
            title.className = 'workbench-dialog__title';
            title.textContent = options.title;
            var body = doc.createElement('div');
            body.id = id + '-body';
            body.className = 'workbench-dialog__body';
            dialog.appendChild(title);
            dialog.appendChild(body);
            renderBody(body, options.body);
            var list = doc.createElement('div');
            list.className = 'workbench-dialog__choices';
            dialog.appendChild(list);
            var actions = doc.createElement('div');
            actions.className = 'workbench-dialog__actions';
            var cancel = button(doc, 'workbench-action workbench-action--secondary', 'Cancel');
            actions.appendChild(cancel);
            dialog.appendChild(actions);
            return new Promise<string>(function(resolve) {
                var chosen: string = null;
                var first: HTMLButtonElement = null;
                (options.choices || []).forEach(function(choice) {
                    var option = button(doc, 'workbench-dialog__choice', '');
                    option.setAttribute('data-choice', choice.value);
                    var label = doc.createElement('span');
                    label.className = 'workbench-dialog__choice-label';
                    label.textContent = choice.label;
                    option.appendChild(label);
                    if (choice.detail) {
                        var detail = doc.createElement('span');
                        detail.className = 'workbench-dialog__choice-detail';
                        detail.textContent = choice.detail;
                        option.appendChild(detail);
                    }
                    option.addEventListener('click', function() {
                        chosen = choice.value;
                        dialog.close();
                    });
                    list.appendChild(option);
                    first = first || option;
                });
                cancel.addEventListener('click', function() {
                    dialog.close();
                });
                dialog.addEventListener('close', function() {
                    if (dialog.parentNode) {
                        dialog.parentNode.removeChild(dialog);
                    }
                    restoreFocus(returnFocusTo);
                    resolve(chosen);
                });
                doc.body.appendChild(dialog);
                dialog.showModal();
                (first || cancel).focus();
            });
        }
    }

    /**
     * A short notice at the bottom of the page that something happened, with an optional action (Undo): one at a
     * time, announced politely, gone after a while unless the pointer or focus is on it, or when Close is pressed.
     */
    export namespace toast {
        export interface ToastOptions {
            message: string;
            actionLabel?: string;
            onAction?: () => void;
            /** Milliseconds before it goes (default 10 s); 0 keeps it until it is closed. */
            timeout?: number;
        }

        var dismissShown: () => void = null;

        /** Shows the notice, replacing one shown before; returns what closes it. */
        export function show(options: ToastOptions): () => void {
            var doc = document;
            if (dismissShown) {
                dismissShown();
            }
            var region = doc.getElementById('workbench-toast-region');
            if (!region) {
                region = doc.createElement('div');
                region.id = 'workbench-toast-region';
                region.className = 'workbench-toast-region';
                region.setAttribute('role', 'status');
                region.setAttribute('aria-live', 'polite');
                doc.body.appendChild(region);
            }
            var element = doc.createElement('div');
            element.className = 'workbench-toast';
            var text = doc.createElement('p');
            text.className = 'workbench-toast__message';
            text.textContent = options.message;
            element.appendChild(text);
            var timer: any = null;
            var hovered = false;
            var focused = false;
            var closed = false;
            var close = function() {
                if (closed) {
                    return;
                }
                closed = true;
                if (timer !== null) {
                    clearTimeout(timer);
                    timer = null;
                }
                if (element.parentNode) {
                    element.parentNode.removeChild(element);
                }
                if (dismissShown === close) {
                    dismissShown = null;
                }
            };
            var wait = typeof options.timeout === 'number' ? options.timeout : 10000;
            var schedule = function() {
                if (timer !== null) {
                    clearTimeout(timer);
                    timer = null;
                }
                if (wait > 0 && !hovered && !focused && !closed) {
                    timer = setTimeout(close, wait);
                }
            };
            if (options.actionLabel && options.onAction) {
                var action = button(doc, 'workbench-toast__action', options.actionLabel);
                action.addEventListener('click', function() {
                    close();
                    options.onAction();
                });
                element.appendChild(action);
            }
            var dismiss = button(doc, 'workbench-toast__close', '');
            dismiss.setAttribute('aria-label', 'Close');
            dismiss.title = 'Close';
            dismiss.textContent = '\u00d7';
            dismiss.addEventListener('click', close);
            element.appendChild(dismiss);
            element.addEventListener('mouseenter', function() { hovered = true; schedule(); });
            element.addEventListener('mouseleave', function() { hovered = false; schedule(); });
            element.addEventListener('focusin', function() { focused = true; schedule(); });
            element.addEventListener('focusout', function() { focused = false; schedule(); });
            element.addEventListener('keydown', function(event: KeyboardEvent) {
                if (event.key === 'Escape') {
                    close();
                }
            });
            region.appendChild(element);
            dismissShown = close;
            schedule();
            return close;
        }

        function button(doc: Document, className: string, label: string): HTMLButtonElement {
            var element = <HTMLButtonElement>doc.createElement('button');
            element.type = 'button';
            element.className = className;
            element.textContent = label;
            return element;
        }
    }

    /**
     * Full screen of the YASQE editors (CodeMirror's fullScreen option) on the Query, Update and Saved queries pages.
     * YASQE's full-screen toggles are icons that take no focus, so a click on one leaves focus on the page around the
     * editor, out of reach of the editor's own Escape key. A click on a toggle therefore focuses its editor, and Escape
     * anywhere on the page leaves full screen (after the editor's own uses of Escape, such as closing the completion
     * list).
     */
    export namespace editorFullscreen {
        function editorAt(node: any): any {
            var wrapper = node && typeof node.closest === 'function' ? node.closest('.CodeMirror') : null;
            return wrapper && wrapper.CodeMirror ? wrapper.CodeMirror : null;
        }

        function onClick(event: Event): void {
            var target: any = event.target;
            var toggle = target && typeof target.closest === 'function'
                ? target.closest('.yasqe_fullscreenBtn, .yasqe_smallscreenBtn') : null;
            var editor = editorAt(toggle);
            if (editor && typeof editor.focus === 'function') {
                editor.focus();
            }
        }

        function onKeyDown(event: KeyboardEvent): void {
            if (event.key !== 'Escape' || event.defaultPrevented) {
                return;
            }
            var target: any = event.target;
            var doc: Document = target && target.ownerDocument ? target.ownerDocument : document;
            // Escape there belongs to the open dialog.
            if (!doc || typeof doc.querySelector !== 'function' || doc.querySelector('dialog[open]')) {
                return;
            }
            var editor = editorAt(doc.querySelector('.CodeMirror.CodeMirror-fullscreen'));
            if (!editor || typeof editor.getOption !== 'function' || !editor.getOption('fullScreen')) {
                return;
            }
            event.preventDefault();
            editor.setOption('fullScreen', false);
            editor.focus();
        }

        /**
         * Installs the listeners once per window. They listen on the window, after the editor and the page had the
         * event, and leave the page's own document listeners as they are.
         */
        export function install(target: Window): void {
            if (!target || typeof target.addEventListener !== 'function'
                    || (<any>target).__workbenchEditorFullscreen) {
                return;
            }
            (<any>target).__workbenchEditorFullscreen = true;
            target.addEventListener('click', onClick);
            target.addEventListener('keydown', onKeyDown);
        }
    }

    if (typeof window !== 'undefined') {
        editorFullscreen.install(window);
    }

    export namespace popover {
        var closeOpenPopover: (returnFocus: boolean) => void = null;

        function focusableIn(panel: HTMLElement): HTMLElement {
            return <HTMLElement>panel.querySelector(
                'input:not([disabled]):not([hidden]), a[href], button:not([disabled]):not([hidden]), [tabindex="0"]');
        }

        export function closeAll(): void {
            if (closeOpenPopover) {
                closeOpenPopover(false);
            }
        }

        export function bind(button: HTMLElement, panel: HTMLElement, options?: PopoverOptions): () => void {
            if (!button || !panel || button.getAttribute('data-workbench-popover-bound') === 'true') {
                return function() {};
            }
            button.setAttribute('data-workbench-popover-bound', 'true');
            var document = button.ownerDocument;
            var settings = options || {};
            var isOpen = function() {
                return button.getAttribute('aria-expanded') === 'true';
            };
            var onDocumentPointer = function(event: Event) {
                var target = <Node>event.target;
                if (!panel.contains(target) && !button.contains(target)) {
                    close(false);
                }
            };
            var onDocumentKey = function(event: KeyboardEvent) {
                if (event.key === 'Escape' && isOpen()) {
                    event.preventDefault();
                    close(true);
                }
            };
            var close = function(returnFocus: boolean) {
                if (!isOpen()) {
                    return;
                }
                button.setAttribute('aria-expanded', 'false');
                panel.hidden = true;
                document.removeEventListener('pointerdown', onDocumentPointer, true);
                document.removeEventListener('keydown', onDocumentKey, true);
                if (closeOpenPopover === close) {
                    closeOpenPopover = null;
                }
                if (returnFocus) {
                    button.focus();
                }
            };
            var open = function() {
                if (isOpen()) {
                    return;
                }
                closeAll();
                button.setAttribute('aria-expanded', 'true');
                panel.hidden = false;
                closeOpenPopover = close;
                document.addEventListener('pointerdown', onDocumentPointer, true);
                document.addEventListener('keydown', onDocumentKey, true);
                if (settings.onOpen) {
                    settings.onOpen(panel);
                }
                var first = focusableIn(panel);
                if (first) {
                    first.focus();
                }
            };
            var onClick = function(event: Event) {
                event.preventDefault();
                if (isOpen()) {
                    close(false);
                } else {
                    open();
                }
            };
            var onButtonKey = function(event: KeyboardEvent) {
                if (event.key === 'ArrowDown' && !isOpen()) {
                    event.preventDefault();
                    open();
                }
            };
            button.addEventListener('click', onClick, false);
            button.addEventListener('keydown', onButtonKey, false);
            return function() {
                close(false);
                button.removeEventListener('click', onClick, false);
                button.removeEventListener('keydown', onButtonKey, false);
                button.removeAttribute('data-workbench-popover-bound');
            };
        }
    }

    var requestIdCounter = 0;

    var motionDisclosureDuration = 180;
    var motionLayoutDuration = 220;
    var motionEasing = 'cubic-bezier(0.2, 0.7, 0.2, 1)';

    interface MotionStyleSnapshot {
        height: string;
        heightPriority: string;
        overflow: string;
        overflowPriority: string;
        opacity: string;
        opacityPriority: string;
    }

    interface DisclosureBoxStyle {
        boxSizing: string;
        paddingTop: string;
        paddingBottom: string;
        borderTopWidth: string;
        borderBottomWidth: string;
        marginBlockStart: string;
        marginBlockEnd: string;
    }

    interface OwnedMotion {
        element: HTMLElement;
        animation: Animation;
        styles: MotionStyleSnapshot;
        complete: () => void;
    }

    interface NativeDisclosureContentState {
        element: HTMLElement;
        inert: boolean;
        ariaHidden: string;
    }

    interface NativeDisclosureState {
        details: HTMLDetailsElement;
        summary: HTMLElement;
        content: NativeDisclosureContentState[];
        requestedOpen: boolean;
        onClick?: (event: Event) => void;
    }

    interface PanelDisclosureState {
        button: HTMLButtonElement;
        panel: HTMLElement;
        owner: HTMLElement;
        inert: boolean;
        ariaHidden: string;
        expanded: boolean;
        focusInPanelOnPress?: boolean;
    }

    interface DisclosureAnchor {
        button: HTMLButtonElement;
        panel: HTMLElement;
        /** The card the pane stays inside, or null (the viewport is the limit). */
        bounds: HTMLElement;
        contentElements: HTMLElement[];
        contentObserver: any;
        contentRefreshPending: boolean;
        contentRefreshFrame: number;
        lastIntrinsicHeight: number;
        lastAvailableHeight: number;
    }

    var ownedMotions: OwnedMotion[] = [];
    var nativeDisclosureStates: NativeDisclosureState[] = [];
    var panelDisclosureStates: PanelDisclosureState[] = [];
    var disclosureAnchors: DisclosureAnchor[] = [];
    var disclosureAnchorObserver: any = null;
    var disclosureAnchorResizeListenerInstalled = false;
    var disclosureAnchorRefreshPending = false;
    var disclosureDismissInstalled = false;
    /** The cards a pane that opens over the page stays inside (M14.3). */
    var disclosureBoundsSelector = '.workbench-island, .workbench-form-card, .query-output, .workbench-page-surface';

    function inlineStyleValue(element: HTMLElement, property: string): string {
        var style: any = element.style;
        return style && style.getPropertyValue ? style.getPropertyValue(property) : style ? style[property] || '' : '';
    }

    function inlineStylePriority(element: HTMLElement, property: string): string {
        var style: any = element.style;
        return style && style.getPropertyPriority ? style.getPropertyPriority(property) : '';
    }

    function captureMotionStyles(element: HTMLElement): MotionStyleSnapshot {
        return {
            height: inlineStyleValue(element, 'height'),
            heightPriority: inlineStylePriority(element, 'height'),
            overflow: inlineStyleValue(element, 'overflow'),
            overflowPriority: inlineStylePriority(element, 'overflow'),
            opacity: inlineStyleValue(element, 'opacity'),
            opacityPriority: inlineStylePriority(element, 'opacity')
        };
    }

    function restoreMotionStyles(element: HTMLElement, styles: MotionStyleSnapshot): void {
        var style: any = element.style;
        if (!style) {
            return;
        }
        if (styles.height) {
            if (style.setProperty) {
                style.setProperty('height', styles.height, styles.heightPriority);
            } else {
                style.height = styles.height;
            }
        } else {
            if (style.removeProperty) {
                style.removeProperty('height');
            } else {
                style.height = '';
            }
        }
        if (styles.overflow) {
            if (style.setProperty) {
                style.setProperty('overflow', styles.overflow, styles.overflowPriority);
            } else {
                style.overflow = styles.overflow;
            }
        } else {
            if (style.removeProperty) {
                style.removeProperty('overflow');
            } else {
                style.overflow = '';
            }
        }
        if (styles.opacity) {
            if (style.setProperty) {
                style.setProperty('opacity', styles.opacity, styles.opacityPriority);
            } else {
                style.opacity = styles.opacity;
            }
        } else {
            if (style.removeProperty) {
                style.removeProperty('opacity');
            } else {
                style.opacity = '';
            }
        }
    }

    function elementHeight(element: HTMLElement): number {
        return element && element.getBoundingClientRect ? element.getBoundingClientRect().height : 0;
    }

    function cssHeightFromBorderBox(element: HTMLElement, borderBoxHeight: number,
                                    style?: DisclosureBoxStyle): number {
        var computedStyle = style || window.getComputedStyle(element);
        if (computedStyle.boxSizing === 'border-box') {
            return borderBoxHeight;
        }
        var verticalInsets = parseFloat(computedStyle.paddingTop) + parseFloat(computedStyle.paddingBottom)
            + parseFloat(computedStyle.borderTopWidth) + parseFloat(computedStyle.borderBottomWidth);
        return Math.max(0, borderBoxHeight - verticalInsets);
    }

    function snapshotDisclosureBoxStyle(style: CSSStyleDeclaration): DisclosureBoxStyle {
        return {
            boxSizing: style.boxSizing,
            paddingTop: style.paddingTop,
            paddingBottom: style.paddingBottom,
            borderTopWidth: style.borderTopWidth,
            borderBottomWidth: style.borderBottomWidth,
            marginBlockStart: style.marginBlockStart,
            marginBlockEnd: style.marginBlockEnd
        };
    }

    function disclosureBoxKeyframe(element: HTMLElement, borderBoxHeight: number,
                                    style: DisclosureBoxStyle): any {
        return {
            height: cssHeightFromBorderBox(element, borderBoxHeight, style) + 'px',
            paddingTop: style.paddingTop,
            paddingBottom: style.paddingBottom,
            borderTopWidth: style.borderTopWidth,
            borderBottomWidth: style.borderBottomWidth,
            marginBlockStart: style.marginBlockStart,
            marginBlockEnd: style.marginBlockEnd
        };
    }

    function collapsedDisclosureKeyframe(): any {
        return {
            height: '0px',
            paddingTop: '0px',
            paddingBottom: '0px',
            borderTopWidth: '0px',
            borderBottomWidth: '0px',
            marginBlockStart: '0px',
            marginBlockEnd: '0px'
        };
    }

    // The share of a disclosure's motion, at its collapsed end, in which its top and bottom borders are 0. Chromium
    // paints a border wider than 0 and narrower than 1 px as one device pixel, so borders that shrink over the whole
    // collapse would leave its last frames two borders tall, and the box would jump from there to hidden.
    var disclosureBorderlessProgress = 0.1;

    /**
     * Keyframes from startBox to endBox in which the top and bottom borders change only while the box is more than
     * disclosureBorderlessProgress away from collapsed: a collapse reaches endBox's borders there and an expansion
     * keeps startBox's borders until there, so an expansion mirrors a collapse. Height, padding and margin change
     * over the whole motion.
     */
    function disclosureKeyframes(startBox: any, endBox: any, expanding: boolean): any[] {
        var borderBox = expanding ? startBox : endBox;
        var borders = {
            offset: expanding ? disclosureBorderlessProgress : 1 - disclosureBorderlessProgress,
            borderTopWidth: borderBox.borderTopWidth,
            borderBottomWidth: borderBox.borderBottomWidth
        };
        return [startBox, borders, endBox];
    }

    function dispatchWorkbenchResize(): void {
        if (window.dispatchEvent && typeof Event !== 'undefined') {
            window.dispatchEvent(new Event('resize'));
        }
    }

    function motionFor(element: HTMLElement): OwnedMotion {
        for (var i = 0; i < ownedMotions.length; i++) {
            if (ownedMotions[i].element === element) {
                return ownedMotions[i];
            }
        }
        return null;
    }

    function removeOwnedMotion(motion: OwnedMotion): void {
        var index = ownedMotions.indexOf(motion);
        if (index >= 0) {
            ownedMotions.splice(index, 1);
        }
    }

    function cancelOwnedMotion(element: HTMLElement): OwnedMotion {
        var motion = motionFor(element);
        if (!motion) {
            return null;
        }
        motion.animation.onfinish = null;
        motion.animation.cancel();
        removeOwnedMotion(motion);
        return motion;
    }

    function reducedMotionRequested(): boolean {
        return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    }

    function startOwnedMotion(element: HTMLElement, keyframes: any[], duration: number,
                              styles: MotionStyleSnapshot, complete: () => void): void {
        if (reducedMotionRequested() || !(<any>element).animate) {
            complete();
            restoreMotionStyles(element, styles);
            return;
        }
        var animation = element.animate(keyframes, {
            duration: duration,
            easing: motionEasing,
            fill: 'forwards'
        });
        var motion: OwnedMotion = {
            element: element,
            animation: animation,
            styles: styles,
            complete: complete
        };
        ownedMotions.push(motion);
        animation.onfinish = function() {
            if (motionFor(element) !== motion) {
                return;
            }
            animation.onfinish = null;
            removeOwnedMotion(motion);
            try {
                complete();
            } finally {
                animation.cancel();
                restoreMotionStyles(element, styles);
            }
        };
    }

    function settleOwnedMotions(): void {
        var pending = ownedMotions.slice(0);
        for (var i = 0; i < pending.length; i++) {
            var motion = pending[i];
            if (motionFor(motion.element) !== motion) {
                continue;
            }
            motion.animation.onfinish = null;
            motion.animation.cancel();
            removeOwnedMotion(motion);
            motion.complete();
            restoreMotionStyles(motion.element, motion.styles);
        }
    }

    function installReducedMotionListener(): void {
        if (!window.matchMedia) {
            return;
        }
        var preference = window.matchMedia('(prefers-reduced-motion: reduce)');
        var settleWhenReduced = function(event: MediaQueryListEvent) {
            if (event.matches) {
                settleOwnedMotions();
            }
        };
        if (preference.addEventListener) {
            preference.addEventListener('change', settleWhenReduced);
        } else if ((<any>preference).addListener) {
            (<any>preference).addListener(settleWhenReduced);
        }
    }

    function nativeDisclosureState(details: HTMLDetailsElement): NativeDisclosureState {
        for (var i = 0; i < nativeDisclosureStates.length; i++) {
            if (nativeDisclosureStates[i].details === details) {
                return nativeDisclosureStates[i];
            }
        }
        return null;
    }

    function applyNativeDisclosureContent(state: NativeDisclosureState, expanded: boolean): void {
        for (var i = 0; i < state.content.length; i++) {
            var content = state.content[i];
            (<any>content.element).inert = expanded ? content.inert : true;
            if (expanded && content.ariaHidden === null) {
                content.element.setAttribute('aria-hidden', 'false');
            } else {
                content.element.setAttribute('aria-hidden', expanded ? content.ariaHidden : 'true');
            }
        }
    }

    function collapsedDisclosureHeight(state: NativeDisclosureState): number {
        var detailsStyle = window.getComputedStyle(state.details);
        var summaryStyle = window.getComputedStyle(state.summary);
        var summaryMargins = parseFloat(summaryStyle.marginTop) + parseFloat(summaryStyle.marginBottom);
        var collapsedBorderBoxHeight = elementHeight(state.summary) + summaryMargins
            + parseFloat(detailsStyle.paddingTop) + parseFloat(detailsStyle.paddingBottom)
            + parseFloat(detailsStyle.borderTopWidth) + parseFloat(detailsStyle.borderBottomWidth);
        return cssHeightFromBorderBox(state.details, collapsedBorderBoxHeight, detailsStyle);
    }

    export function setNativeDisclosureOpen(details: HTMLDetailsElement, expanded: boolean, animate?: boolean): void {
        var state = nativeDisclosureState(details);
        if (!state) {
            installNativeDisclosure(details);
            state = nativeDisclosureState(details);
        }
        if (!state || details.hidden || (<any>details).inert) {
            return;
        }
        var shouldAnimate = animate !== false;
        var existingMotion = motionFor(details);
        if (state.requestedOpen === expanded && !existingMotion) {
            details.open = expanded;
            state.summary.setAttribute('aria-expanded', expanded ? 'true' : 'false');
            applyNativeDisclosureContent(state, expanded);
            return;
        }

        var detailsStyle = window.getComputedStyle(details);
        var startHeight = cssHeightFromBorderBox(details, elementHeight(details), detailsStyle);
        var motion = cancelOwnedMotion(details);
        var styles = motion ? motion.styles : captureMotionStyles(details);
        state.requestedOpen = expanded;
        state.summary.setAttribute('aria-expanded', expanded ? 'true' : 'false');

        if (expanded) {
            details.open = true;
            applyNativeDisclosureContent(state, true);
        } else {
            applyNativeDisclosureContent(state, false);
        }

        if (details.classList.contains('workbench-nav-group__disclosure') && expanded) {
            var siblingGroups = document.querySelectorAll('#navigation .workbench-nav-group__disclosure');
            for (var i = 0; i < siblingGroups.length; i++) {
                var sibling = <HTMLDetailsElement>siblingGroups[i];
                var siblingState = nativeDisclosureState(sibling);
                if (sibling !== details && siblingState && siblingState.requestedOpen) {
                    setNativeDisclosureOpen(sibling, false, shouldAnimate);
                }
            }
        }

        if (!shouldAnimate) {
            details.open = expanded;
            restoreMotionStyles(details, styles);
            return;
        }

        var endHeight = expanded
            ? cssHeightFromBorderBox(details, elementHeight(details), window.getComputedStyle(details))
            : collapsedDisclosureHeight(state);
        if (!details.open && !expanded) {
            restoreMotionStyles(details, styles);
            return;
        }
        details.style.overflow = 'hidden';
        startOwnedMotion(details, [
            { height: startHeight + 'px' },
            { height: endHeight + 'px' }
        ], motionDisclosureDuration, styles, function() {
            details.open = expanded;
            state.summary.setAttribute('aria-expanded', expanded ? 'true' : 'false');
            applyNativeDisclosureContent(state, expanded);
        });
    }

    export function installNativeDisclosure(details: HTMLDetailsElement): void {
        if (!details || nativeDisclosureState(details)) {
            return;
        }
        var summary: HTMLElement = null;
        for (var i = 0; i < details.children.length; i++) {
            if (details.children[i].tagName.toLowerCase() === 'summary') {
                summary = <HTMLElement>details.children[i];
                break;
            }
        }
        if (!summary) {
            return;
        }
        var content: NativeDisclosureContentState[] = [];
        for (var j = 0; j < details.children.length; j++) {
            var child = <HTMLElement>details.children[j];
            if (child === summary) {
                continue;
            }
            content.push({
                element: child,
                inert: !!(<any>child).inert,
                ariaHidden: child.getAttribute('aria-hidden')
            });
        }
        var state: NativeDisclosureState = {
            details: details,
            summary: summary,
            content: content,
            requestedOpen: details.open
        };
        nativeDisclosureStates.push(state);
        details.setAttribute('data-workbench-motion-ready', 'true');
        summary.setAttribute('aria-expanded', details.open ? 'true' : 'false');
        applyNativeDisclosureContent(state, details.open);
        state.onClick = function(event: Event) {
            event.preventDefault();
            setNativeDisclosureOpen(details, !state.requestedOpen, true);
        };
        summary.addEventListener('click', state.onClick, true);
    }

    /** Forget an installed native disclosure and remove its summary listener (a route that is left). */
    export function releaseNativeDisclosure(details: HTMLDetailsElement): void {
        var state = nativeDisclosureState(details);
        if (!state) {
            return;
        }
        nativeDisclosureStates.splice(nativeDisclosureStates.indexOf(state), 1);
        state.summary.removeEventListener('click', state.onClick, true);
        details.removeAttribute('data-workbench-motion-ready');
    }

    function panelDisclosureState(button: HTMLButtonElement, panel: HTMLElement,
                                  owner: HTMLElement): PanelDisclosureState {
        for (var i = 0; i < panelDisclosureStates.length; i++) {
            if (panelDisclosureStates[i].panel === panel) {
                return panelDisclosureStates[i];
            }
        }
        var initialAriaHidden = panel.getAttribute('aria-hidden');
        var state: PanelDisclosureState = {
            button: button,
            panel: panel,
            owner: owner,
            inert: !!(<any>panel).inert,
            ariaHidden: typeof initialAriaHidden === 'undefined' ? null : initialAriaHidden,
            expanded: button.getAttribute('aria-expanded') === 'true'
        };
        panelDisclosureStates.push(state);
        return state;
    }

    function disclosureAnchorTrack(panel: HTMLElement): HTMLElement {
        if (!panel || !panel.closest) {
            return null;
        }
        return <HTMLElement>panel.closest('.workbench-disclosure-track, .query-actions-toolbar, .query-result-toolbar__disclosures')
            || <HTMLElement>panel.closest('.workbench-disclosure');
    }

    function disclosureBounds(panel: HTMLElement): HTMLElement {
        return <HTMLElement>panel.closest(disclosureBoundsSelector);
    }

    /**
     * The horizontal room a pane has: the viewport less 8 px on either side, its card's content box, and the padding
     * box of every element between them that clips what overflows it sideways (the result area does).
     */
    function disclosureRoom(panel: HTMLElement, bounds: HTMLElement): { left: number; right: number } {
        var room = { left: 8, right: document.documentElement.clientWidth - 8 };
        for (var box: any = panel.parentNode; box && box.getBoundingClientRect; box = box === bounds ? null : box.parentNode) {
            var style = window.getComputedStyle(box);
            var card = box === bounds;
            if (card || /^(clip|hidden|auto|scroll)$/.test(style.overflowX)) {
                var rect = box.getBoundingClientRect();
                room.left = Math.max(room.left, rect.left + parseFloat(style.borderLeftWidth)
                    + (card ? parseFloat(style.paddingLeft) : 0));
                room.right = Math.min(room.right, rect.right - parseFloat(style.borderRightWidth)
                    - (card ? parseFloat(style.paddingRight) : 0));
            }
        }
        return room;
    }

    /** The vertical space an overlaid pane can use without escaping its viewport or a clipping container. */
    function disclosureVerticalRoom(panel: HTMLElement): { top: number; bottom: number } {
        var rootStyle = window.getComputedStyle(document.documentElement);
        var viewportInset = parseFloat(rootStyle.fontSize) || 16;
        var room = { top: 0, bottom: window.innerHeight - viewportInset };
        for (var box: any = panel.parentNode; box && box.getBoundingClientRect; box = box.parentNode) {
            var style = window.getComputedStyle(box);
            if (/^(clip|hidden|auto|scroll)$/.test(style.overflowY)) {
                var rect = box.getBoundingClientRect();
                room.top = Math.max(room.top, rect.top + (parseFloat(style.borderTopWidth) || 0));
                room.bottom = Math.min(room.bottom, rect.bottom - (parseFloat(style.borderBottomWidth) || 0));
            }
        }
        return room;
    }

    /**
     * Place an open pane over the page (M14.3): just below its button, or below the whole toolbar the button is in
     * so that it never covers the toolbar's other buttons, with its end at the button's end (its start in
     * right-to-left text), moved inward to stay inside its card, and no wider than the card's content. The
     * stylesheet positions the panel absolutely from these values, so opening it moves nothing.
     */
    function refreshDisclosureAnchor(button: HTMLButtonElement, panel: HTMLElement, bounds: HTMLElement,
                                     constrainHeight: boolean): void {
        var frame = <HTMLElement>panel.offsetParent;
        if (!frame || panel.hidden || button.hidden || button.disabled || button.getClientRects().length === 0) {
            return;
        }
        var room = disclosureRoom(panel, bounds);
        panel.style.setProperty('--workbench-disclosure-max-width', Math.max(0, room.right - room.left) + 'px');
        var buttonRect = button.getBoundingClientRect();
        var width = panel.getBoundingClientRect().width;
        var start = window.getComputedStyle(panel).direction === 'rtl' ? buttonRect.left : buttonRect.right - width;
        var left = Math.max(room.left, Math.min(room.right - width, start));
        var toolbar = button.closest('.workbench-action-toolbar');
        var bottom = toolbar ? toolbar.getBoundingClientRect().bottom : buttonRect.bottom;
        var frameRect = frame.getBoundingClientRect();
        panel.style.setProperty('--workbench-disclosure-left',
            (left - frameRect.left - frame.clientLeft + frame.scrollLeft) + 'px');
        panel.style.setProperty('--workbench-disclosure-top',
            (bottom - frameRect.top - frame.clientTop + frame.scrollTop) + 'px');
        if (constrainHeight) {
            var verticalRoom = disclosureVerticalRoom(panel);
            var panelTop = panel.getBoundingClientRect().top;
            panel.style.setProperty('--workbench-disclosure-max-height',
                Math.max(0, verticalRoom.bottom - panelTop) + 'px');
        }
        var anchorOffset = Math.max(4, Math.min(width - 4, (buttonRect.left + buttonRect.right) / 2 - left));
        panel.style.setProperty('--workbench-disclosure-anchor-x', anchorOffset + 'px');
    }

    function disclosureAnchorResize(entries: any[]): void {
        var refreshAnchors = false;
        for (var entryIndex = 0; entries && entryIndex < entries.length; entryIndex++) {
            var target = entries[entryIndex].target;
            var observed = false;
            for (var anchorIndex = 0; anchorIndex < disclosureAnchors.length; anchorIndex++) {
                var anchor = disclosureAnchors[anchorIndex];
                if (anchor.contentElements.indexOf(target) >= 0) {
                    observed = true;
                    scheduleDisclosureContentRefresh(anchor);
                }
                if (anchor.button === target || anchor.panel === target || anchor.bounds === target) {
                    observed = true;
                    refreshAnchors = true;
                }
            }
            if (!observed) {
                refreshAnchors = true;
            }
        }
        if (refreshAnchors) {
            scheduleDisclosureAnchorRefresh();
        }
    }

    function refreshDisclosureAnchors(): void {
        disclosureAnchorRefreshPending = false;
        for (var i = 0; i < disclosureAnchors.length; i++) {
            placeDisclosure(disclosureAnchors[i]);
        }
    }

    function disclosureStateFor(anchor: DisclosureAnchor): PanelDisclosureState {
        for (var i = 0; i < panelDisclosureStates.length; i++) {
            if (panelDisclosureStates[i].button === anchor.button && panelDisclosureStates[i].panel === anchor.panel) {
                return panelDisclosureStates[i];
            }
        }
        return null;
    }

    function disclosureAnchorIsCurrent(anchor: DisclosureAnchor, state: PanelDisclosureState): boolean {
        return !!anchor && !!state && disclosureAnchors.indexOf(anchor) >= 0
            && panelDisclosureStates.indexOf(state) >= 0 && anchor.button === state.button && anchor.panel === state.panel
            && anchor.button.isConnected && anchor.panel.isConnected && (!state.owner || state.owner.isConnected)
            && state.expanded && anchor.button.getAttribute('aria-expanded') === 'true';
    }

    function disclosureIntrinsicHeight(panel: HTMLElement): number {
        var style = window.getComputedStyle(panel);
        var borderHeight = (parseFloat(style.borderTopWidth) || 0) + (parseFloat(style.borderBottomWidth) || 0);
        return Math.max(elementHeight(panel), panel.scrollHeight + borderHeight);
    }

    function disclosureAvailableHeight(panel: HTMLElement): number {
        var room = disclosureVerticalRoom(panel);
        return Math.max(0, room.bottom - Math.max(room.top, panel.getBoundingClientRect().top));
    }

    function disclosureTargetUsedElsewhere(target: HTMLElement, except: DisclosureAnchor): boolean {
        for (var i = 0; i < disclosureAnchors.length; i++) {
            var anchor = disclosureAnchors[i];
            if (anchor === except) {
                continue;
            }
            if (anchor.button === target || anchor.panel === target || anchor.bounds === target
                    || anchor.contentElements.indexOf(target) >= 0) {
                return true;
            }
        }
        return false;
    }

    /** Keep direct intrinsic children observed as dynamic content is added or removed. */
    function syncDisclosureContentTargets(anchor: DisclosureAnchor): void {
        var current: HTMLElement[] = [];
        for (var childIndex = 0; childIndex < anchor.panel.children.length; childIndex++) {
            current.push(<HTMLElement>anchor.panel.children[childIndex]);
        }
        for (var previousIndex = 0; previousIndex < anchor.contentElements.length; previousIndex++) {
            var previous = anchor.contentElements[previousIndex];
            if (current.indexOf(previous) < 0 && disclosureAnchorObserver
                    && !disclosureTargetUsedElsewhere(previous, anchor)) {
                disclosureAnchorObserver.unobserve(previous);
            }
        }
        if (disclosureAnchorObserver) {
            for (var currentIndex = 0; currentIndex < current.length; currentIndex++) {
                if (anchor.contentElements.indexOf(current[currentIndex]) < 0) {
                    disclosureAnchorObserver.observe(current[currentIndex]);
                }
            }
        }
        anchor.contentElements = current;
    }

    function scheduleDisclosureContentRefresh(anchor: DisclosureAnchor): void {
        if (!anchor || anchor.contentRefreshPending) {
            return;
        }
        anchor.contentRefreshPending = true;
        var refresh = function() {
            anchor.contentRefreshPending = false;
            anchor.contentRefreshFrame = 0;
            if (disclosureAnchors.indexOf(anchor) < 0) {
                return;
            }
            syncDisclosureContentTargets(anchor);
            var state = disclosureStateFor(anchor);
            if (!disclosureAnchorIsCurrent(anchor, state) || motionFor(anchor.panel)) {
                return;
            }
            var intrinsicHeight = disclosureIntrinsicHeight(anchor.panel);
            var availableHeight = disclosureAvailableHeight(anchor.panel);
            if (intrinsicHeight === anchor.lastIntrinsicHeight && availableHeight === anchor.lastAvailableHeight) {
                return;
            }
            revealOpenedDisclosure(anchor, state);
        };
        if (window.requestAnimationFrame) {
            anchor.contentRefreshFrame = window.requestAnimationFrame(refresh);
        } else {
            refresh();
        }
    }

    function observeDisclosureContent(anchor: DisclosureAnchor): void {
        var MutationObserverConstructor = (<any>window).MutationObserver;
        if (MutationObserverConstructor) {
            anchor.contentObserver = new MutationObserverConstructor(function() {
                if (disclosureAnchors.indexOf(anchor) >= 0) {
                    syncDisclosureContentTargets(anchor);
                    scheduleDisclosureContentRefresh(anchor);
                }
            });
            anchor.contentObserver.observe(anchor.panel, { childList: true, characterData: true, subtree: true });
        }
        syncDisclosureContentTargets(anchor);
    }

    function releaseDisclosureContent(anchor: DisclosureAnchor): void {
        if (anchor.contentObserver) {
            anchor.contentObserver.disconnect();
            anchor.contentObserver = null;
        }
        if (anchor.contentRefreshPending && anchor.contentRefreshFrame && window.cancelAnimationFrame) {
            window.cancelAnimationFrame(anchor.contentRefreshFrame);
        }
        anchor.contentRefreshPending = false;
        anchor.contentRefreshFrame = 0;
        if (disclosureAnchorObserver) {
            for (var i = 0; i < anchor.contentElements.length; i++) {
                if (!disclosureTargetUsedElsewhere(anchor.contentElements[i], anchor)) {
                    disclosureAnchorObserver.unobserve(anchor.contentElements[i]);
                }
            }
        }
        anchor.contentElements = [];
    }

    /** Stop watching an anchor's card unless another pane is in it too. */
    function unwatchDisclosureBounds(anchor: DisclosureAnchor): void {
        var bounds = anchor.bounds;
        anchor.bounds = null;
        if (bounds && disclosureAnchorObserver && !disclosureTargetUsedElsewhere(bounds, anchor)) {
            disclosureAnchorObserver.unobserve(bounds);
        }
    }

    /**
     * Place a pane, and watch the card it is in now: a card that grows (a taller editor, a new callout) moves the
     * button the pane hangs from, and a pane may be bound before it is placed in its card.
     */
    function placeDisclosure(anchor: DisclosureAnchor, constrainHeight?: boolean): void {
        var bounds = disclosureBounds(anchor.panel);
        if (bounds !== anchor.bounds) {
            unwatchDisclosureBounds(anchor);
            anchor.bounds = bounds;
            if (bounds && disclosureAnchorObserver) {
                disclosureAnchorObserver.observe(bounds);
            }
        }
        refreshDisclosureAnchor(anchor.button, anchor.panel, bounds, constrainHeight !== false);
    }

    function scheduleDisclosureAnchorRefresh(): void {
        if (disclosureAnchorRefreshPending) {
            return;
        }
        disclosureAnchorRefreshPending = true;
        if (window.requestAnimationFrame) {
            window.requestAnimationFrame(refreshDisclosureAnchors);
        } else {
            refreshDisclosureAnchors();
        }
    }

    function registerDisclosureAnchor(button: HTMLButtonElement, panel: HTMLElement): DisclosureAnchor {
        for (var i = 0; i < disclosureAnchors.length; i++) {
            if (disclosureAnchors[i].panel === panel) {
                return disclosureAnchors[i];
            }
        }

        var anchor: DisclosureAnchor = {
            button: button,
            panel: panel,
            bounds: null,
            contentElements: [],
            contentObserver: null,
            contentRefreshPending: false,
            contentRefreshFrame: 0,
            lastIntrinsicHeight: -1,
            lastAvailableHeight: -1
        };
        disclosureAnchors.push(anchor);
        if (!disclosureAnchorResizeListenerInstalled) {
            window.addEventListener('resize', scheduleDisclosureAnchorRefresh);
            disclosureAnchorResizeListenerInstalled = true;
        }
        if (!disclosureAnchorObserver && (<any>window).ResizeObserver) {
            var ResizeObserverConstructor = (<any>window).ResizeObserver;
            disclosureAnchorObserver = new ResizeObserverConstructor(disclosureAnchorResize);
        }
        if (disclosureAnchorObserver) {
            disclosureAnchorObserver.observe(button);
            disclosureAnchorObserver.observe(panel);
        }
        observeDisclosureContent(anchor);
        placeDisclosure(anchor);
        return anchor;
    }

    function expandedDisclosures(): PanelDisclosureState[] {
        return panelDisclosureStates.filter(function(state) {
            return state.expanded;
        });
    }

    /**
     * A press outside an open pane and its toggle closes the pane (M14.3). Safari does not focus a button that is
     * clicked: a press on the toggle moves focus from the pane to an element around the toggle (the page, the outlet)
     * before the click closes the pane, so the press remembers that focus was in the pane.
     */
    function dismissDisclosuresOutside(event: Event): void {
        var target = <Node>event.target;
        expandedDisclosures().forEach(function(state) {
            state.focusInPanelOnPress = state.button.contains(target) && state.panel.contains(document.activeElement);
            // A pane in the page flow (a form's Advanced settings, C2) is part of its form, not over the page.
            var overlay = !window.getComputedStyle
                || !/^(static|relative|sticky)$/.test(window.getComputedStyle(state.panel).position);
            if (overlay && !state.panel.contains(target) && !state.button.contains(target)) {
                setDisclosureExpanded(state.button, state.panel, state.owner, false, true);
            }
        });
    }

    /**
     * Escape in an open pane, or on its toggle, closes the pane; focus returns to the toggle (M14.3). Safari does not
     * focus a button that is clicked, so focus on an element around the toggle (the page, the outlet) counts as well.
     */
    function dismissDisclosureOnEscape(event: KeyboardEvent): void {
        if (event.key !== 'Escape' || event.defaultPrevented) {
            return;
        }
        var focused = document.activeElement;
        expandedDisclosures().forEach(function(state) {
            if (state.panel.contains(focused) || !!focused && focused.contains(state.button)) {
                event.preventDefault();
                setDisclosureExpanded(state.button, state.panel, state.owner, false, true);
                state.button.focus();
            }
        });
    }

    /** Listen for presses and Escape only while a pane is open. */
    function syncDisclosureDismiss(): void {
        var listen = expandedDisclosures().length > 0;
        if (listen === disclosureDismissInstalled) {
            return;
        }
        disclosureDismissInstalled = listen;
        if (listen) {
            document.addEventListener('pointerdown', dismissDisclosuresOutside, true);
            document.addEventListener('keydown', dismissDisclosureOnEscape, false);
        } else {
            document.removeEventListener('pointerdown', dismissDisclosuresOutside, true);
            document.removeEventListener('keydown', dismissDisclosureOnEscape, false);
        }
    }

    export function releaseDisclosure(button: HTMLButtonElement, panel: HTMLElement,
                                      owner?: HTMLElement): void {
        if (!panel) {
            return;
        }
        var motion = cancelOwnedMotion(panel);
        if (motion) {
            restoreMotionStyles(panel, motion.styles);
        }
        for (var stateIndex = panelDisclosureStates.length - 1; stateIndex >= 0; stateIndex--) {
            var released = panelDisclosureStates[stateIndex];
            if (released.panel === panel) {
                // Give the panel back as it was before it was bound. A page rendered again in place keeps these
                // elements and binds them again, taking the panel's inert and aria-hidden as its open state: a
                // closed panel's inert would make the pane it opens ignore every click.
                (<any>panel).inert = released.inert;
                if (released.ariaHidden === null) {
                    panel.removeAttribute('aria-hidden');
                } else {
                    panel.setAttribute('aria-hidden', released.ariaHidden);
                }
                panelDisclosureStates.splice(stateIndex, 1);
            }
        }

        for (var anchorIndex = disclosureAnchors.length - 1; anchorIndex >= 0; anchorIndex--) {
            var anchor = disclosureAnchors[anchorIndex];
            if (anchor.panel === panel || button && anchor.button === button) {
                releaseDisclosureContent(anchor);
                if (disclosureAnchorObserver) {
                    if (!disclosureTargetUsedElsewhere(anchor.button, anchor)) {
                        disclosureAnchorObserver.unobserve(anchor.button);
                    }
                    if (!disclosureTargetUsedElsewhere(anchor.panel, anchor)) {
                        disclosureAnchorObserver.unobserve(anchor.panel);
                    }
                }
                disclosureAnchors.splice(anchorIndex, 1);
                unwatchDisclosureBounds(anchor);
            }
        }
        if (disclosureAnchors.length === 0) {
            if (disclosureAnchorResizeListenerInstalled) {
                window.removeEventListener('resize', scheduleDisclosureAnchorRefresh);
                disclosureAnchorResizeListenerInstalled = false;
            }
            if (disclosureAnchorObserver) {
                disclosureAnchorObserver.disconnect();
                disclosureAnchorObserver = null;
            }
        }
        if (owner) {
            owner.classList.remove('is-open');
        }
        syncDisclosureDismiss();
    }

    /** Open or close a pane; an open pane listens for a press outside it and for Escape (M14.3). */
    /**
     * A pane that opens over the page (M14.3) past the bottom of the window scrolls the page just enough to show it,
     * but never so far that its button goes under the sticky context bar (the page's top scroll padding).
     */
    function revealOpenedPane(button: HTMLElement, panel: HTMLElement, height: number,
                              room: { top: number; bottom: number }): void {
        if (typeof window.scrollBy !== 'function' || window.getComputedStyle(panel).position !== 'absolute') {
            return;
        }
        var overflow = panel.getBoundingClientRect().top + height - room.bottom;
        if (overflow <= 0) {
            return;
        }
        var clearTop = parseFloat(window.getComputedStyle(document.documentElement).scrollPaddingTop) || 0;
        var distance = Math.min(overflow, button.getBoundingClientRect().top - Math.max(clearTop, room.top));
        var remaining = distance;
        for (var box: any = panel.parentNode; box && box !== document.body
                && box !== document.documentElement && remaining > 0; box = box.parentNode) {
            var style = window.getComputedStyle(box);
            if (/^(hidden|auto|scroll)$/.test(style.overflowY)) {
                var available = box.scrollHeight - box.clientHeight - box.scrollTop;
                var scroll = Math.min(remaining, Math.max(0, available));
                if (scroll > 0) {
                    box.scrollTop += scroll;
                    remaining -= scroll;
                }
            }
        }
        if (remaining > 0) {
            window.scrollBy(0, remaining);
        }
    }

    /** Re-anchor after opening; animation can temporarily remove the absolute pane from the scroll range. */
    function revealOpenedDisclosure(anchor: DisclosureAnchor, state: PanelDisclosureState): void {
        if (!disclosureAnchorIsCurrent(anchor, state)) {
            return;
        }
        var panel = anchor.panel;
        panel.style.removeProperty('--workbench-disclosure-max-height');
        placeDisclosure(anchor, false);
        var intrinsicHeight = disclosureIntrinsicHeight(panel);
        var room = disclosureVerticalRoom(panel);
        var revealHeight = Math.min(intrinsicHeight, Math.max(0, room.bottom - room.top));
        revealOpenedPane(anchor.button, panel, revealHeight, room);
        if (disclosureAnchorIsCurrent(anchor, state)) {
            placeDisclosure(anchor);
            anchor.lastIntrinsicHeight = disclosureIntrinsicHeight(panel);
            anchor.lastAvailableHeight = disclosureAvailableHeight(panel);
        }
    }

    export function setDisclosureExpanded(button: HTMLButtonElement, panel: HTMLElement, owner: HTMLElement,
                                         expanded: boolean, animate?: boolean): void {
        applyDisclosureExpanded(button, panel, owner, expanded, animate);
        syncDisclosureDismiss();
    }

    function applyDisclosureExpanded(button: HTMLButtonElement, panel: HTMLElement, owner: HTMLElement,
                                         expanded: boolean, animate?: boolean): void {
        if (!button || !panel) {
            return;
        }
        var anchor = registerDisclosureAnchor(button, panel);
        var state = panelDisclosureState(button, panel, owner);
        if (button.hidden || button.disabled) {
            state.expanded = false;
            button.setAttribute('aria-expanded', 'false');
            panel.hidden = true;
            (<any>panel).inert = true;
            panel.setAttribute('aria-hidden', 'true');
            if (owner) {
                owner.classList.remove('is-open');
            }
            return;
        }
        var anchorTrack = disclosureAnchorTrack(panel);
        if (expanded && anchorTrack) {
            for (var disclosureIndex = 0; disclosureIndex < panelDisclosureStates.length; disclosureIndex++) {
                var siblingDisclosure = panelDisclosureStates[disclosureIndex];
                if (siblingDisclosure.panel !== panel
                        && disclosureAnchorTrack(siblingDisclosure.panel) === anchorTrack
                        && !siblingDisclosure.panel.hidden) {
                    // Remove the previous row synchronously so the new panel's
                    // connector never points across a closing disclosure.
                    setDisclosureExpanded(siblingDisclosure.button, siblingDisclosure.panel,
                        siblingDisclosure.owner, false, false);
                }
            }
        }
        var existingMotion = motionFor(panel);
        if (state.expanded === expanded && !existingMotion) {
            button.setAttribute('aria-expanded', expanded ? 'true' : 'false');
            panel.hidden = !expanded;
            (<any>panel).inert = expanded ? state.inert : true;
            if (expanded && state.ariaHidden === null) {
                panel.setAttribute('aria-hidden', 'false');
            } else {
                panel.setAttribute('aria-hidden', expanded ? state.ariaHidden : 'true');
            }
            if (owner) {
                owner.classList.toggle('is-open', expanded);
            }
            if (expanded) {
                placeDisclosure(anchor);
            }
            return;
        }

        var startHeight = existingMotion ? elementHeight(panel) : (panel.hidden ? 0 : elementHeight(panel));
        // Copy the animated box values before canceling: getComputedStyle returns a live declaration, so
        // reading it after cancelOwnedMotion would use the unanimated styles instead of the current frame.
        var computedPanelStyle = snapshotDisclosureBoxStyle(window.getComputedStyle(panel));
        var motion = cancelOwnedMotion(panel);
        var styles = motion ? motion.styles : captureMotionStyles(panel);
        state.expanded = expanded;
        button.setAttribute('aria-expanded', expanded ? 'true' : 'false');
        if (owner) {
            owner.classList.toggle('is-open', expanded);
        }
        var focusLeftPanelOnPress = !!state.focusInPanelOnPress
            && (!document.activeElement || document.activeElement.contains(button));
        state.focusInPanelOnPress = false;
        if (!expanded && panel.contains && (panel.contains(document.activeElement) || focusLeftPanelOnPress)) {
            button.focus();
        }
        panel.hidden = false;
        if (expanded) {
            placeDisclosure(anchor);
        }
        (<any>panel).inert = expanded ? state.inert : true;
        if (expanded && state.ariaHidden === null) {
            panel.setAttribute('aria-hidden', 'false');
        } else {
            panel.setAttribute('aria-hidden', expanded ? state.ariaHidden : 'true');
        }
        if (expanded) {
            revealOpenedDisclosure(anchor, state);
        }
        var endHeight = expanded ? elementHeight(panel) : 0;
        var endPanelStyle = snapshotDisclosureBoxStyle(window.getComputedStyle(panel));
        dispatchWorkbenchResize();
        if (animate === false) {
            panel.hidden = !expanded;
            restoreMotionStyles(panel, styles);
            if (expanded) {
                revealOpenedDisclosure(anchor, state);
            }
            return;
        }
        panel.style.overflow = 'hidden';
        var startBox = expanded && !existingMotion
            ? collapsedDisclosureKeyframe()
            : disclosureBoxKeyframe(panel, startHeight, computedPanelStyle);
        var endBox = expanded
            ? disclosureBoxKeyframe(panel, endHeight, endPanelStyle)
            : collapsedDisclosureKeyframe();
        var keyframes = disclosureKeyframes(startBox, endBox, expanded);
        startOwnedMotion(panel, keyframes, motionDisclosureDuration, styles, function() {
            panel.hidden = !expanded;
            (<any>panel).inert = expanded ? state.inert : true;
            if (expanded && state.ariaHidden === null) {
                panel.setAttribute('aria-hidden', 'false');
            } else {
                panel.setAttribute('aria-hidden', expanded ? state.ariaHidden : 'true');
            }
            if (expanded) {
                revealOpenedDisclosure(anchor, state);
            }
        });
    }

    export function setElementExpanded(element: HTMLElement, expanded: boolean, animate?: boolean): void {
        if (!element || element.hidden) {
            return;
        }
        var existingMotion = motionFor(element);
        var wasExpanded = window.getComputedStyle(element).display !== 'none';
        if (wasExpanded === expanded && !existingMotion) {
            (<any>element).inert = !expanded;
            element.setAttribute('aria-hidden', expanded ? 'false' : 'true');
            return;
        }

        var startHeight = existingMotion ? elementHeight(element) : (wasExpanded ? elementHeight(element) : 0);
        var computedStartStyle = window.getComputedStyle(element);
        var startStyle = snapshotDisclosureBoxStyle(computedStartStyle);
        var startOpacity = existingMotion ? computedStartStyle.opacity : '0';
        var motion = cancelOwnedMotion(element);
        var styles = motion ? motion.styles : captureMotionStyles(element);
        element.style.display = '';
        (<any>element).inert = !expanded;
        element.setAttribute('aria-hidden', expanded ? 'false' : 'true');
        var endHeight = expanded ? elementHeight(element) : 0;
        var endStyle = snapshotDisclosureBoxStyle(window.getComputedStyle(element));

        if (animate === false || !expanded) {
            element.style.display = expanded ? '' : 'none';
            restoreMotionStyles(element, styles);
            return;
        }
        element.style.overflow = 'hidden';
        var startBox = existingMotion
            ? disclosureBoxKeyframe(element, startHeight, startStyle) : collapsedDisclosureKeyframe();
        startBox.opacity = startOpacity;
        var endBox = disclosureBoxKeyframe(element, endHeight, endStyle);
        endBox.opacity = window.getComputedStyle(element).opacity;
        var keyframes = disclosureKeyframes(startBox, endBox, true);
        startOwnedMotion(element, keyframes, motionDisclosureDuration, styles, function() {
            element.style.display = '';
        });
    }

    export function animateElementOpacity(element: HTMLElement, visible: boolean, complete?: () => void): void {
        if (!element) {
            if (complete) {
                complete();
            }
            return;
        }
        var existingMotion = motionFor(element);
        var computedStyle = window.getComputedStyle ? window.getComputedStyle(element) : null;
        var computedOpacity = computedStyle ? parseFloat(computedStyle.opacity) : 1;
        var startOpacity = existingMotion ? computedOpacity : (visible ? 0 : computedOpacity);
        var motion = cancelOwnedMotion(element);
        var styles = motion ? motion.styles : captureMotionStyles(element);
        startOwnedMotion(element, [
            { opacity: String(startOpacity) },
            { opacity: visible ? '1' : '0' }
        ], motionLayoutDuration, styles, function() {
            if (complete) {
                complete();
            }
        });
    }

    addLoad(installReducedMotionListener);

    function createFallbackRequestId(): string {
        requestIdCounter += 1;
        var timestampPart = ('000000000000' + Date.now().toString(16)).slice(-12);
        var counterPart = ('00000000' + requestIdCounter.toString(16)).slice(-8);
        var randomPart = '';
        var cryptoObject: any = (<any>window).crypto || (<any>window).msCrypto;

        if (cryptoObject && cryptoObject.getRandomValues) {
            var buffer = new Uint16Array(4);
            cryptoObject.getRandomValues(buffer);
            for (var i = 0; i < buffer.length; i++) {
                randomPart += ('0000' + buffer[i].toString(16)).slice(-4);
            }
        } else {
            while (randomPart.length < 16) {
                randomPart += ('00000000' + Math.floor(Math.random() * 0xffffffff).toString(16)).slice(-8);
            }
            randomPart = randomPart.substring(0, 16);
        }

        return timestampPart + '-' + randomPart.substring(0, 4) + '-4'
            + randomPart.substring(4, 7) + '-a' + randomPart.substring(7, 10)
            + '-' + randomPart.substring(10, 16) + counterPart.substring(0, 6);
    }

    export function generateRequestId(): string {
        var cryptoObject: any = (<any>window).crypto || (<any>window).msCrypto;
        if (cryptoObject && cryptoObject.randomUUID) {
            return cryptoObject.randomUUID();
        }
        return createFallbackRequestId();
    }

    /**
     * Give every select under root the shared chevron while keeping the native control. Exported for content built
     * after the page was decorated (the query result's panes).
     */
    export function wrapSelects(root: any): void {
        var doc = root.ownerDocument || root;
        var selects = root.querySelectorAll('select');
        var iconNamespace = 'http://www.w3.org/2000/svg';
        for (var i = 0; i < selects.length; i++) {
            var select = <HTMLSelectElement>selects[i];
            if (select.parentElement && select.parentElement.classList.contains('workbench-select-control')) {
                continue;
            }

            var parent = select.parentNode;
            if (!parent) {
                continue;
            }

            var control = doc.createElement('span');
            control.className = 'workbench-select-control';
            parent.insertBefore(control, select);
            control.appendChild(select);

            var chevron = doc.createElementNS(iconNamespace, 'svg');
            chevron.setAttribute('class', 'workbench-action-icon workbench-select-chevron');
            chevron.setAttribute('viewBox', '0 0 24 24');
            chevron.setAttribute('width', '16');
            chevron.setAttribute('height', '16');
            chevron.setAttribute('focusable', 'false');
            chevron.setAttribute('aria-hidden', 'true');
            var chevronPath = doc.createElementNS(iconNamespace, 'path');
            chevronPath.setAttribute('d', 'm6 9 6 6 6-6');
            chevron.appendChild(chevronPath);
            control.appendChild(chevron);
        }
    }

    /**
     * The decorations every page gets: animated native disclosures (details elements), button/panel disclosures
     * whose panels open below their toolbar, and the shared select chevron. Run for the document once it loads and
     * for the outlet on every route mount; the returned function releases the disclosures this call installed.
     */
    export function decoratePage(root: any): () => void {
        var allDisclosures = root.querySelectorAll('details');
        var installed: HTMLDetailsElement[] = [];
        for (var i = 0; i < allDisclosures.length; i++) {
            var details = <HTMLDetailsElement>allDisclosures[i];
            if (!nativeDisclosureState(details)) {
                installNativeDisclosure(details);
                installed.push(details);
            }
        }
        var releaseDisclosures = detailDisclosure.bindAll(root);
        wrapSelects(root);
        return function() {
            releaseDisclosures();
            for (var j = 0; j < installed.length; j++) {
                releaseNativeDisclosure(installed[j]);
            }
        };
    }

    export interface FormOwner {
        /** The displayed route URL, or null for a legacy document without a router. */
        url: string;
        isCurrent: () => boolean;
    }

    /** Async writes retain their original page and actual form, including across same-URL return visits. */
    export function captureFormOwner(form: HTMLFormElement): FormOwner {
        var router: any = (<any>workbench).router;
        if (router && typeof router.isRunning === 'function' && router.isRunning()
                && typeof router.captureFormOwner === 'function') {
            return router.captureFormOwner(form);
        }
        return { url: null, isCurrent: () => !!form && form.isConnected !== false };
    }

    /**
     * Submit a form from a script, for example after a confirmation dialog: through the in-page router when it
     * runs and can show the answer (M10.1), natively otherwise.
     */
    export function submitForm(form: HTMLFormElement): void {
        protectSubmittedForm(form);
        var router: any = (<any>workbench).router;
        if (router && typeof router.submit === 'function') {
            router.submit(form);
        } else {
            form.submit();
        }
    }

    /** Keep the token on Workbench requests; never put it on an external form or fetch. */
    export function csrfToken(): string {
        return getCookie('rdf4j-workbench-csrf');
    }

    export function csrfHeaders(url?: string): { [name: string]: string } {
        var token = csrfToken();
        if (!token) {
            return {};
        }
        var target = new URL(url || document.location.href, document.location.href);
        return target.origin === document.location.origin ? { 'X-RDF4J-CSRF-Token': token } : {};
    }

    /** The cancellation protocol shared by streamed Query, Explain and Explore. */
    export namespace cancellation {
        export type Action = 'cancel-query' | 'cancel-explain';
        export const generationParameter = 'workbench-operation-generation';

        interface Options {
            leaving?: boolean;
            fetcher?: typeof fetch;
            generation?: string;
        }

        interface Pending {
            leaving: boolean;
            result: Promise<boolean>;
            finishPause?: () => void;
        }

        type Attempt = 'confirmed' | 'retry' | 'failed';
        const markerHeader = 'X-RDF4J-Workbench-Cancellation';
        const defaultMaxAttempts = 50;
        const pending = new Map<string, Pending>();

        function maxAttempts(): number {
            const app = document.getElementById('workbench-app');
            const configured = Number(app && app.getAttribute('data-workbench-cancellation-max-attempts'));
            return Number.isSafeInteger(configured) && configured > 0 ? configured : defaultMaxAttempts;
        }

        async function send(fetcher: typeof fetch, url: string, request: RequestInit,
                            operation: Pending): Promise<Attempt> {
            const controller = !operation.leaving && typeof AbortController !== 'undefined'
                ? new AbortController() : null;
            const timeout = controller && setTimeout(() => {
                if (!operation.leaving) {
                    controller.abort();
                }
            }, 5000);
            try {
                const response = await fetcher(url, controller
                    ? Object.assign({ signal: controller.signal }, request) : request);
                switch (response.status) {
                    case 204:
                        return 'confirmed';
                    case 404:
                        return response.headers?.get(markerHeader) === 'owner-unknown' ? 'retry' : 'failed';
                    case 408:
                    case 502:
                    case 503:
                    case 504:
                        return 'retry';
                    default:
                        return 'failed';
                }
            } catch (error) {
                return controller?.signal.aborted || error?.name === 'TypeError' ? 'retry' : 'failed';
            } finally {
                if (controller) {
                    clearTimeout(timeout);
                }
            }
        }

        /** This delay keeps registration races and busy replicas from causing a burst of POSTs. */
        function pause(attempt: number, operation: Pending): Promise<void> {
            const base = Math.min(160, 20 * Math.pow(2, attempt - 1));
            return new Promise<void>(resolve => {
                const wait = setTimeout(resolve, base + Math.floor(Math.random() * 40));
                operation.finishPause = () => {
                    clearTimeout(wait);
                    resolve();
                };
            }).then(() => { operation.finishPause = null; });
        }

        function markLeaving(operation: Pending): void {
            operation.leaving = true;
            operation.finishPause?.();
        }

        export function post(url: string, action: Action, id: string, options?: Options): Promise<boolean> {
            if (!id) {
                return Promise.resolve(false);
            }
            const key = JSON.stringify([url, action, id, options?.generation]);
            const existing = pending.get(key);
            if (existing) {
                if (options?.leaving) {
                    markLeaving(existing);
                }
                return existing.result;
            }
            const operation: Pending = { leaving: !!options?.leaving, result: null };
            operation.result = retry(url, action, id, operation, options);
            pending.set(key, operation);
            const release = () => { pending.delete(key); };
            operation.result.then(release, release);
            return operation.result;
        }

        async function retry(url: string, action: Action, id: string, operation: Pending,
                             options?: Options): Promise<boolean> {
            const maximum = operation.leaving ? 1 : maxAttempts();
            const fetcher = options?.fetcher || (window.fetch && window.fetch.bind(window));
            const field = action === 'cancel-explain' ? 'explain-request-id' : 'query-request-id';
            let body = 'action=' + action + '&' + field + '=' + encodeURIComponent(id);
            if (options?.generation) {
                body += '&' + generationParameter + '=' + encodeURIComponent(options.generation);
            }
            const request: RequestInit = {
                method: 'POST',
                credentials: 'same-origin',
                headers: Object.assign({ 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8' },
                    workbench.csrfHeaders(url)),
                body,
                redirect: 'manual',
                // Only the POST that is sent can outlive pagehide. The browser may still refuse it.
                keepalive: true
            };
            const onPageHide = (event: PageTransitionEvent) => {
                if (!event.persisted) {
                    markLeaving(operation);
                }
            };
            if (!operation.leaving) {
                window.addEventListener('pagehide', onPageHide);
            }
            try {
                for (let attempt = 1; fetcher && attempt <= maximum; attempt++) {
                    const result = await send(fetcher, url, request, operation);
                    if (result === 'confirmed') {
                        return true;
                    }
                    if (result === 'failed' || operation.leaving || attempt === maximum) {
                        break;
                    }
                    // During a backoff, pagehide can use the next attempt immediately as the final keepalive POST.
                    await pause(attempt, operation);
                }
            } finally {
                window.removeEventListener('pagehide', onPageHide);
            }
            if (!operation.leaving) {
                const operation = action === 'cancel-explain' ? 'explanation' : 'query';
                toast.show({ message: 'Could not confirm ' + operation + ' cancellation. The ' + operation
                    + ' may still be running.' });
            }
            return false;
        }
    }

    function normalizeCookiePath(value: string): string {
        var path = String(value || '').trim();
        if (!path) {
            return '/';
        }
        if (path.charAt(0) !== '/' || /[;\s?#]/.test(path)) {
            return '';
        }
        path = path.replace(/\/+$/, '');
        return path || '/';
    }

    function cookiePathContains(path: string, parentPath: string): boolean {
        return parentPath === '/' ? path !== '/' : path.indexOf(parentPath + '/') === 0;
    }

    function cookiePathMatchesRequest(path: string, requestPath: string): boolean {
        return path === '/' || requestPath === path || requestPath.indexOf(path + '/') === 0;
    }

    function genericForbiddenDetail(detail: string): boolean {
        return /^(?:http\s+)?403\s+forbidden\.?$|^forbidden\.?$/i.test(String(detail || '').trim());
    }

    function structuredForbiddenResponseDetail(value: any, depth: number = 0): string {
        if (!value || typeof value !== 'object') {
            return '';
        }
        if (depth > 2) {
            return '';
        }
        var fields = [value.error, value.message, value.detail];
        for (var index = 0; index < fields.length; index++) {
            var field = fields[index];
            if (typeof field === 'string' && field.trim() && !genericForbiddenDetail(field)) {
                return field;
            }
            if (field && typeof field === 'object' && field !== value) {
                var nestedDetail = structuredForbiddenResponseDetail(field, depth + 1);
                if (nestedDetail) {
                    return nestedDetail;
                }
            }
        }
        return '';
    }

    function parsedForbiddenResponseDetail(body: string): { parsed: boolean; detail: string } {
        var parsed = false;
        try {
            var wholeBody = JSON.parse(body);
            if (wholeBody && typeof wholeBody === 'object') {
                parsed = true;
                var wholeBodyDetail = structuredForbiddenResponseDetail(wholeBody);
                if (wholeBodyDetail) {
                    return { parsed: true, detail: wholeBodyDetail };
                }
            }
        } catch (error) {
            // A non-JSON response may contain newline-delimited JSON records.
        }
        var lineStart = 0;
        for (var index = 0; index <= body.length; index++) {
            if (index === body.length || body.charAt(index) === '\n') {
                var line = body.substring(lineStart, index).replace(/\r$/, '').trim();
                lineStart = index + 1;
                if (line) {
                    try {
                        var parsedLine = JSON.parse(line);
                        parsed = parsed || !!parsedLine && typeof parsedLine === 'object';
                        var lineDetail = structuredForbiddenResponseDetail(parsedLine);
                        if (lineDetail) {
                            return { parsed: true, detail: lineDetail };
                        }
                    } catch (error) {
                        // Continue through the body once; a plain-text line is not a structured error.
                    }
                }
            }
        }
        return { parsed: parsed, detail: '' };
    }

    export function responseSummary(text: string, contentType: string): string {
        var summary = String(text || '');
        if (/html/i.test(contentType)) {
            summary = summary.replace(/<(script|style|head)\b[\s\S]*?<\/\1\s*>/gi, ' ').replace(/<[^>]*>/g, ' ')
                .replace(/&#(\d+);/g, (entity: string, code: string) => String.fromCharCode(Number(code)))
                .replace(/&(lt|gt|quot|apos|nbsp|ndash|mdash|amp);/g, (entity: string, name: string) =>
                    (<any>{ lt: '<', gt: '>', quot: '"', apos: '\'', nbsp: ' ', ndash: '–', mdash: '—', amp: '&' })[name]);
        }
        summary = summary.replace(/\s+/g, ' ').trim();
        return summary.length > 300 ? summary.substring(0, 300) + '…' : summary;
    }

    function summarizeForbiddenResponse(response: any, contentType?: string): string {
        var detail = response && typeof response === 'object'
            ? structuredForbiddenResponseDetail(response) : '';
        if (!detail && typeof response === 'string') {
            var parsed = parsedForbiddenResponseDetail(response);
            if (parsed.detail) {
                detail = parsed.detail;
            } else if (!parsed.parsed) {
                detail = response;
            }
        }
        if (genericForbiddenDetail(detail)) {
            detail = '';
        }
        var summaryContentType = contentType || '';
        if (!/html/i.test(summaryContentType) && /^\s*(?:<!doctype\s+html|<(?:html|head|body)\b)/i.test(detail)) {
            summaryContentType = 'text/html';
        }
        return responseSummary(detail, summaryContentType);
    }

    export function forbiddenResponseMessage(action: string, response?: any, contentType?: string): string {
        var message = 'Workbench could not ' + action + ' (HTTP 403 Forbidden). '
            + 'Refresh this page and try again. If the error persists, clear the cookies for this Workbench site '
            + 'in your browser settings, then refresh the page and try again.';
        var summary = summarizeForbiddenResponse(response, contentType);
        return summary ? message + '\n' + summary : message;
    }

    /** Expire only the more-specific CSRF cookie that can shadow this Workbench context's token after an upgrade. */
    export function clearStaleCsrfCookieForRequest(url: string): void {
        var mount = document.getElementById('workbench-app');
        if (!mount) {
            return;
        }
        var contextPathValue = mount.getAttribute('data-workbench-context-path');
        var basePathValue = mount.getAttribute('data-workbench-base-path');
        if (contextPathValue == null || basePathValue == null) {
            return;
        }
        var contextPath = normalizeCookiePath(contextPathValue);
        var basePath = normalizeCookiePath(basePathValue);
        if (!contextPath || !basePath || !cookiePathContains(basePath, contextPath)) {
            return;
        }

        var target: URL;
        try {
            target = new URL(url || document.location.href, document.location.href);
        } catch (error) {
            return;
        }
        if (target.origin !== document.location.origin || !cookiePathMatchesRequest(basePath, target.pathname)) {
            return;
        }

        var cookie = 'rdf4j-workbench-csrf=; Path=' + basePath + '; Max-Age=0; SameSite=Strict';
        if (document.location.protocol === 'https:') {
            cookie += '; Secure';
        }
        try {
            document.cookie = cookie;
        } catch (error) {
            // A sandboxed document may reject cookie access; preserve the original request error either way.
        }
    }

    /** Runs before native form submission and before router FormData captures dynamically rendered forms. */
    export function protectSubmittedForm(form: HTMLFormElement, methodOverride?: string, actionOverride?: string): void {
        if (!form) {
            return;
        }
        var method = String(methodOverride || form.method || form.getAttribute('method') || 'get').toLowerCase();
        var input = <HTMLInputElement>form.querySelector('input[name="_csrf"]');
        if (method !== 'post') {
            if (input && input.getAttribute('data-rdf4j-csrf') === 'true') {
                input.parentNode.removeChild(input);
            }
            return;
        }
        var action = actionOverride || form.getAttribute('action') || document.location.href;
        if (new URL(action, document.location.href).origin !== document.location.origin) {
            if (input && input.getAttribute('data-rdf4j-csrf') === 'true') {
                input.parentNode.removeChild(input);
            }
            return;
        }
        var token = csrfToken();
        if (!token) {
            return;
        }
        if (!input) {
            input = document.createElement('input');
            input.type = 'hidden';
            input.setAttribute('name', '_csrf');
            form.appendChild(input);
        }
        input.setAttribute('data-rdf4j-csrf', 'true');
        input.value = token;
    }

    var csrfHooksInstalled = false;

    export function installCsrfProtection(): void {
        var forms = document.getElementsByTagName('form');
        for (var i = 0; i < forms.length; i++) {
            protectSubmittedForm(forms[i]);
        }
        if (csrfHooksInstalled) {
            return;
        }
        // Capture submissions before the page router serializes their form data.
        document.addEventListener('submit', function(event) {
            var submitter = <HTMLElement>(<SubmitEvent>event).submitter;
            protectSubmittedForm(<HTMLFormElement>event.target,
                submitter && submitter.getAttribute('formmethod'),
                submitter && submitter.getAttribute('formaction'));
        }, true);
        csrfHooksInstalled = true;
        // Third-party query widgets also use jQuery AJAX; read the current cookie for each unsafe request.
        var jquery: any = (<any>globalThis).jQuery || (<any>globalThis).$;
        if (!jquery || !jquery.ajaxPrefilter) {
            return;
        }
        jquery.ajaxPrefilter(function(options: any) {
            var method = String(options.type || options.method || 'GET').toUpperCase();
            if (method === 'GET' || method === 'HEAD' || method === 'OPTIONS' || method === 'TRACE') {
                return;
            }
            var headers = csrfHeaders(options.url || document.location.href);
            if (headers['X-RDF4J-CSRF-Token']) {
                options.headers = Object.assign(options.headers || {}, headers);
            }
        });
    }

    export interface LoadRoutine {
        (ev?: Event): void;
    }

    // The following is to allow composed XSLT style sheets to each add
    // functions to the window.onload event.
    function chain(args: LoadRoutine[]): LoadRoutine {
            return function() {
            for (var i = 0; i < args.length; i++) {
                args[i]();
            }
        }
    }

    // Note that the way this is currently constructed, functions added with
    // addLoad() will be executed in the order that they were added.
    //
    // @see
    // http://onwebdevelopment.blogspot.com/2008/07/chaining-functions-in-javascript.html
    // @param fn
    // function to add
    export function addLoad(fn: LoadRoutine) {
        window.onload = typeof (window.onload) == 'function' ? chain([
            window.onload, fn]) : fn;
    }

    /**
     * Retrieves the value of the cookie with the given name.
     * 
     * @param {String} name The name of the cookie to retrieve.
     * @returns {String} The value of the given cookie, or an empty string if it
     *          doesn't exist.
     */
    export function getCookie(name: string) {
        var cookies = document.cookie.split(';');
        var rval = '';
        for (var i = 0; i < cookies.length; i++) {
            var cookie = cookies[i];
            var eq = cookie.indexOf('=');
            if (name == cookie.substr(0, eq).replace(/^\s+|\s+$/g, '')) {
                rval = decodeURIComponent(cookie.substr(eq + 1).replace(/\+/g,
                    '%20'));
                break;
            }
        }
        return rval;
    }

    /**
     * Parses workbench URL query strings into processable arrays.
     * 
     * @returns an array of the 'name=value' substrings of the URL query string
     */
    export function getQueryStringElements() {
        var href = document.location.href;
        return href.substring(href.indexOf('?') + 1).split(
            decodeURIComponent('%26'));
    }
}

/**
 * Decorate the whole document once it has loaded: the shell, and the page of a route that is not mounted through
 * the route registry. Router-ready routes decorate their outlet from their mount (workbench.decoratePage).
 */
workbench.addLoad(function decorateDocument() {
    workbench.installCsrfProtection();
    workbench.decoratePage(document);
});
