// @ts-check
const http = require('node:http');
const https = require('node:https');
const { test, expect } = require('@playwright/test');
const { createSeededRepository, deleteRepository, setQueryEditor, uniqueRepositoryId } = require('./workbench-test-helpers');

// Two separately configured Boot instances, each with an independent data directory and the same CSRF key.
const first = process.env.RDF4J_E2E_ROUND_ROBIN_A;
const second = process.env.RDF4J_E2E_ROUND_ROBIN_B;
test.skip(!first || !second, 'Requires the origins of two Workbench nodes with connection credentials disabled');

test('a query form loaded on A executes on B with the same public origin and no servlet session', async ({ page, request }) => {
    const nodes = [new URL(first), new URL(second)];
    const id = uniqueRepositoryId('round-robin');
    const created = [];
    const path = '/rdf4j-workbench/repositories';
    const ingress = http.createServer((browserRequest, browserResponse) => {
        // Only browser Workbench requests belong here. Re-entry by a backend client exposes an incorrect public target.
        if (!browserRequest.url.startsWith('/rdf4j-workbench/')) {
            browserResponse.writeHead(404).end();
            return;
        }
        const node = browserRequest.method === 'POST' ? nodes[1] : nodes[0];
        const transport = node.protocol === 'https:' ? https : http;
        const upstream = transport.request(new URL(browserRequest.url, node), {
            method: browserRequest.method, headers: browserRequest.headers
        }, response => {
            browserResponse.writeHead(response.statusCode, response.headers);
            response.pipe(browserResponse);
        });
        upstream.on('error', () => browserResponse.writeHead(502).end());
        browserRequest.pipe(upstream);
    });
    try {
        for (const [index, node] of nodes.entries()) {
            const server = new URL('/rdf4j-server', node).href;
            await createSeededRepository(request, server, id, { graphs: [] });
            created.push(server);
            const seeded = await request.post(`${server}/repositories/${id}/statements`, {
                headers: { 'Content-Type': 'text/turtle' },
                data: `<urn:node:${index}> <urn:is> <urn:here> .`
            });
            expect(seeded.ok()).toBeTruthy();
        }
        await new Promise((resolve, reject) => ingress.once('error', reject).listen(0, '127.0.0.1', resolve));
        const origin = `http://127.0.0.1:${ingress.address().port}`;
        await page.goto(`${origin}${path}/NONE/server`);
        await expect(page.locator('#workbench-server')).toHaveValue(`${nodes[0].origin}/rdf4j-server`);
        await expect(page.locator('#server-user, #server-password')).toHaveCount(0);
        await page.goto(`${origin}${path}/${id}/query`);
        await page.locator('.CodeMirror').first().waitFor();
        await setQueryEditor(page, 'SELECT ?node WHERE { ?node <urn:is> <urn:here> }');
        const executed = page.waitForResponse(response => response.request().method() === 'POST'
            && new URL(response.url()).pathname === `${path}/${id}/query`
            && new URLSearchParams(response.request().postData() || '').get('action') === 'exec');
        await page.locator('#exec').click();
        expect((await executed).status()).toBe(200);
        await expect(page.locator('#query-results')).toContainText('urn:node:1');
        await expect(page.locator('#query-results')).not.toContainText('urn:node:0');
        expect((await page.context().cookies(origin)).map(cookie => cookie.name)).not.toContain('JSESSIONID');
    } finally {
        ingress.closeAllConnections();
        if (ingress.listening) {
            await new Promise(resolve => ingress.close(resolve));
        }
        for (const server of created) {
            await deleteRepository(request, server, id);
        }
    }
});
