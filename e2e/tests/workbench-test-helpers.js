const fs = require('node:fs');
const path = require('node:path');

const REPOSITORY_ROOT = path.resolve(__dirname, '../..');
const SEED_GRAPHS = {
    bsbm: {
        context: 'http://example.org/graph/bsbm',
        file: path.join(REPOSITORY_ROOT,
            'testsuites/sparql/src/main/resources/testcases-sparql-1.1/bsbm/bsbm-100.ttl')
    },
    spl: {
        context: 'http://example.org/graph/spl',
        file: path.join(REPOSITORY_ROOT, 'core/spin/src/main/resources/schema/spl.spin.ttl')
    }
};

async function typeIntoCodeMirror(page, index, value) {
    await page.locator('.CodeMirror').nth(index).click();
    await page.keyboard.press('ControlOrMeta+A');
    await page.keyboard.press('Backspace');
    await page.keyboard.type(value);
    await page.waitForFunction(([editorIndex, expectedValue]) => {
        return document.querySelectorAll('.CodeMirror')[editorIndex].CodeMirror.getValue() === expectedValue;
    }, [index, value]);
}

/**
 * An origin the server may import from (run.sh approves it) where nothing listens, so a URL there is refused. Set
 * RDF4J_E2E_REFUSED_URL_ORIGIN and the server's org.eclipse.rdf4j.workbench.add-url-allowed-origins together.
 */
function refusedUrlOrigin() {
    return (process.env.RDF4J_E2E_REFUSED_URL_ORIGIN || 'http://127.0.0.1:9').replace(/\/+$/, '');
}

function workbenchBaseUrl() {
    return (process.env.RDF4J_WORKBENCH_BASE_URL || 'http://127.0.0.1:8080/rdf4j-workbench').replace(/\/+$/, '');
}

/** Post as a Workbench client, using the per-session token issued on a safe request in this API context. */
async function postWorkbench(request, url, options = {}) {
    const base = new URL(workbenchBaseUrl());
    const target = new URL(url);
    if (target.origin !== base.origin || !target.pathname.startsWith(`${base.pathname}/`)) {
        throw new Error(`Expected a Workbench URL under ${base.origin}${base.pathname}`);
    }

    const bootstrap = await request.get(`${workbenchBaseUrl()}/repositories/NONE/repositories`);
    if (!bootstrap.ok()) {
        throw new Error(`Opening the Workbench session failed with HTTP ${bootstrap.status()}`);
    }
    const csrfCookie = (await request.storageState()).cookies.find(cookie =>
        cookie.name === 'rdf4j-workbench-csrf' && cookie.domain.replace(/^\./, '') === base.hostname
        && base.pathname.startsWith(cookie.path));
    if (!csrfCookie || !/^[0-9a-f]{64}$/.test(csrfCookie.value)) {
        throw new Error('Workbench did not issue a valid per-session CSRF token');
    }
    return request.post(url, {
        ...options,
        headers: { ...options.headers, 'X-RDF4J-CSRF-Token': csrfCookie.value }
    });
}

function serverBaseUrl() {
    return (process.env.RDF4J_SERVER_BASE_URL || 'http://127.0.0.1:8080/rdf4j-server').replace(/\/+$/, '');
}

/**
 * The host name or address at which the RDF4J Server reaches this test process, for endpoints a spec serves itself
 * (such as a SPARQL endpoint behind a SPARQLRepository). A server in a Docker container has a loopback of its own, so
 * run.sh gives the container's gateway to the host in RDF4J_E2E_HOST_FROM_SERVER.
 */
function hostFromServer() {
    return process.env.RDF4J_E2E_HOST_FROM_SERVER || '127.0.0.1';
}

/** The local address to listen on so that the server reaches a listener at hostFromServer(). */
function listenAddressForServer() {
    return hostFromServer() === '127.0.0.1' ? '127.0.0.1' : '0.0.0.0';
}

/** Returns a repository id that no other spec run uses. */
function uniqueRepositoryId(prefix) {
    return `${prefix}-${process.pid}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
}

function memoryRepositoryConfiguration(repositoryId, label) {
    return `@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix config: <tag:rdf4j.org,2023:config/> .
[] a config:Repository ;
   config:rep.id "${repositoryId}" ;
   rdfs:label "${label}" ;
   config:rep.impl [
      config:rep.type "openrdf:SailRepository" ;
      config:sail.impl [ config:sail.type "openrdf:MemoryStore" ; config:mem.persist false ]
   ] .`;
}

/**
 * Creates a disposable memory repository and loads the BSBM review sample into the graph
 * http://example.org/graph/bsbm (and the SPIN library schema into http://example.org/graph/spl when
 * options.graphs contains 'spl'). Specs call it in test.beforeAll and deleteRepository in test.afterAll.
 */
async function createSeededRepository(request, baseUrl, repositoryId, options = {}) {
    const graphs = options.graphs || ['bsbm'];
    const repositoryUrl = `${baseUrl.replace(/\/+$/, '')}/repositories/${encodeURIComponent(repositoryId)}`;
    const existing = await request.get(repositoryUrl);
    if (![400, 404].includes(existing.status())) {
        throw new Error(`Refusing to use non-absent disposable repository ${repositoryId}: GET ${existing.status()}`);
    }
    const created = await request.put(repositoryUrl, {
        headers: { 'Content-Type': 'text/turtle' },
        data: memoryRepositoryConfiguration(repositoryId, options.label || 'Workbench seeded fixture')
    });
    if (![200, 201, 204].includes(created.status())) {
        throw new Error(`Creating repository ${repositoryId} failed with HTTP ${created.status()}`);
    }
    for (const name of graphs) {
        const graph = SEED_GRAPHS[name];
        if (!graph) {
            throw new Error(`Unknown seed graph ${name}`);
        }
        const loaded = await request.post(
            `${repositoryUrl}/statements?context=${encodeURIComponent('<' + graph.context + '>')}`, {
                headers: { 'Content-Type': 'text/turtle' },
                data: fs.readFileSync(graph.file)
            });
        if (![200, 204].includes(loaded.status())) {
            throw new Error(`Loading ${name} into ${repositoryId} failed with HTTP ${loaded.status()}`);
        }
    }
    return repositoryUrl;
}

function repositoryPageUrl(repositoryId, view) {
    return `${workbenchBaseUrl()}/repositories/${encodeURIComponent(repositoryId)}/${view}`;
}

async function openQueryPage(page, repositoryId, options = {}) {
    if (options.viewport !== false) {
        await page.setViewportSize(options.viewport || { width: 1440, height: 900 });
    }
    await page.goto(repositoryPageUrl(repositoryId, 'query') + (options.search || ''),
        { waitUntil: 'domcontentloaded' });
    await page.locator('#query-form').waitFor({ state: 'visible', timeout: 15000 });
    await page.locator('.CodeMirror').first().waitFor({ state: 'visible' });
}

async function setQueryEditor(page, query, index = 0) {
    await page.locator('.CodeMirror').nth(index).evaluate((element, value) => {
        element.CodeMirror.setValue(value);
    }, query);
}

/** Runs a query with the Execute button and waits until the streamed result has finished. */
async function runQuery(page, query) {
    await setQueryEditor(page, query);
    await page.locator('#exec').click();
    await page.locator('#query-results').waitFor({ state: 'visible' });
    await page.waitForFunction(() => {
        const results = document.querySelector('#query-results');
        const status = results && results.querySelector('.query-result-status');
        return !!results && results.getAttribute('aria-busy') === 'false' && !!status
            && !!status.textContent && !/Receiving|Loading/.test(status.textContent);
    }, null, { timeout: 30000 });
}

/**
 * Waits until the page shows a view. Links and forms change the page without loading a document, so wait for this
 * instead of a navigation. The router marks the outlet with the view id, and as ready once the view's scripts have
 * mounted it; the URL changes in the same step, so pass options.url (a string, RegExp or predicate, as for
 * page.waitForURL) when the page already shows the same view, for example the next step of a form.
 */
async function waitForRoute(page, viewId, options = {}) {
    const timeout = options.timeout || 15000;
    if (options.url) {
        await page.waitForURL(options.url, { timeout, waitUntil: 'commit' });
    }
    await page.locator(`#workbench-outlet[data-workbench-route="${viewId}"][data-workbench-route-ready="true"]`)
        .waitFor({ state: 'attached', timeout });
}

/**
 * Signs in on the Connection page as a user does: user and password under Advanced settings, then Enter. The server
 * keeps the credentials in the session, so later requests of the page's context (page.request too) are the user's; no
 * cookie holds them, and the page names the signed-in user.
 */
async function signInOnConnectionPage(page, user, password) {
    const { expect } = require('@playwright/test');
    await page.goto(`${workbenchBaseUrl()}/repositories/NONE/server`, { waitUntil: 'domcontentloaded' });
    await waitForRoute(page, 'server');
    await page.locator('#server-auth-toggle').click();
    await page.locator('#server-user').fill(user);
    await page.locator('#server-password').fill(password);
    // The Advanced settings pane opens over the form, so submit from the password field as a user does with Enter.
    await Promise.all([
        page.waitForURL((url) => !/\/NONE\/server(?:[?#]|$)/.test(url.toString()), { timeout: 15000 }),
        page.locator('#server-password').press('Enter')
    ]);
    const cookies = (await page.context().cookies()).map((cookie) => cookie.name);
    expect(cookies, 'credentials are never stored in a cookie').not.toContain('server-user-password');
    await expect(page.locator('#workbench-menu-sheet .workbench-menu-sheet__context')).toContainText(user);
}

/**
 * Wait until a write sent in place (Update, Add, Remove or Clear, plan task M14.2) is done: its page stays and its
 * status shows the tick.
 */
async function waitForWriteDone(page, viewId, options = {}) {
    const timeout = options.timeout || 15000;
    await waitForRoute(page, viewId, { timeout });
    await page.locator('#workbench-outlet .workbench-submit-status[data-state="done"]').waitFor({ state: 'visible', timeout });
}

async function deleteRepository(request, baseUrl, repositoryId) {
    const repositoryUrl = `${baseUrl.replace(/\/+$/, '')}/repositories/${encodeURIComponent(repositoryId)}`;
    const deleted = await request.delete(repositoryUrl).catch(() => null);
    return deleted ? deleted.status() : null;
}

/**
 * Whether specs save screenshots that only document a state for a person to review (no assertion reads them).
 * They are saved by default, but not on CI, which keeps no test output; E2E_EVIDENCE_SCREENSHOTS=true or false
 * decides either way.
 */
function evidenceScreenshots() {
    const requested = process.env.E2E_EVIDENCE_SCREENSHOTS;
    return requested ? requested === 'true' : !process.env.CI;
}

/**
 * A path for an evidence file (a screenshot, measurements) of the running test: under `directory` when the spec's
 * environment variable names one, otherwise in Playwright's per-test output directory (e2e/test-results, which git
 * ignores), so runs neither write into the repository nor share a fixed temporary directory. Its directory exists.
 * Call it inside a test; check evidenceScreenshots() first for evidence that is optional.
 */
function evidencePath(directory, ...segments) {
    const { test } = require('@playwright/test');
    const file = directory ? path.join(directory, ...segments) : test.info().outputPath(...segments);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    return file;
}

/** Show a view of the graph explorer (`graph`, `table`, `cards`, `matrix`, `timeline`, `map` or `chart`) from its View menu. */
async function chooseGraphView(explorer, mode) {
    await explorer.locator('.view-menu > summary').click();
    await explorer.locator(`.view-menu-popover button[data-view="${mode}"]`).click();
}

/** Runs a query on the Graph page as a user does: "Add to graph" takes it and adds what it returns to the graph. */
async function addQueryToGraph(explorer, query) {
    const { expect } = require('@playwright/test');
    const dialog = await startAddingQuery(explorer, query);
    await expect(dialog).toBeHidden({ timeout: 30000 });
}

/** As addQueryToGraph, without waiting for the answer. The dialog stays open until it is there. */
async function startAddingQuery(explorer, query) {
    await explorer.locator('.graph-toolbar').getByRole('button', { name: 'Add to graph' }).click();
    const dialog = explorer.page().getByRole('dialog', { name: 'Add to graph' });
    await dialog.getByRole('textbox', { name: 'What to add' }).fill(query);
    await dialog.getByRole('button', { name: 'Add', exact: true }).click();
    return dialog;
}

module.exports = {
    SEED_GRAPHS,
    addQueryToGraph,
    chooseGraphView,
    createSeededRepository,
    deleteRepository,
    evidencePath,
    evidenceScreenshots,
    hostFromServer,
    listenAddressForServer,
    memoryRepositoryConfiguration,
    openQueryPage,
    postWorkbench,
    refusedUrlOrigin,
    repositoryPageUrl,
    runQuery,
    serverBaseUrl,
    setQueryEditor,
    signInOnConnectionPage,
    startAddingQuery,
    typeIntoCodeMirror,
    uniqueRepositoryId,
    waitForRoute,
    waitForWriteDone,
    workbenchBaseUrl
};
