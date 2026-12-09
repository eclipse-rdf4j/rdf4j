const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { installDetailDisclosureTemplateRuntime } = require('./workbench-detail-disclosure-runtime.js');

const scripts = require('./workbench-scripts.js').compiledScriptsDir();

function loadExportMarkup({ search = '', cookie = '', configuredFormat = 'application/n-quads', browserDate = Date, onRender } = {}) {
	const window = { location: { search } };
	const workbench = {
		getCookie(name) {
			return name === 'Accept' ? cookie : '';
		}
	};
	installDetailDisclosureTemplateRuntime(workbench);
	const context = vm.createContext({
		Date: browserDate,
		URLSearchParams,
		window,
		workbench
	});
	const source = fs.readFileSync(path.join(scripts, 'workbenchViews.js'), 'utf8');
	vm.runInContext(source, context, { filename: 'workbenchViews.js' });
	const runtime = {
		nothing: '',
		html(strings, ...values) { return { strings: Array.from(strings), values }; },
		render() {}
	};
	const template = context.workbench.views.pageTemplate({
		viewId: 'export', vars: [], rows: [], metadata: { 'export-formats': [
			{ value: 'application/n-quads', label: 'N-Quads', extension: 'nq', graphs: true },
			{ value: 'application/n-triples', label: 'N-Triples', extension: 'nt', graphs: false },
			{ value: 'application/rdf+xml', label: 'RDF/XML', extension: 'rdf', graphs: false }
		] }
	}, {
		basePath: '/workbench',
		repositoryId: 'repo-1',
		workbench: {
			defaults: {
				'default-Accept': 'application/rdf+xml',
				'default-export-format': configuredFormat
			},
			graphDownloadFormats: [
				'application/rdf+xml RDF/XML',
				'application/n-triples N-Triples',
				'application/n-quads N-Quads'
			]
		}
	}, runtime);
	if (onRender) { onRender(template); }
	return flatten(template);
}

function flatten(value) {
	if (Array.isArray(value)) {
		return value.map(flatten).join('');
	}
	if (value && Array.isArray(value.strings) && Array.isArray(value.values)) {
		let result = '';
		for (let index = 0; index < value.strings.length; index++) {
			result += value.strings[index];
			if (index < value.values.length) {
				result += flatten(value.values[index]);
			}
		}
		return result;
	}
	return value === null || typeof value === 'undefined' ? '' : String(value);
}

function selectedFormats(markup) {
	const select = markup.match(/<select id="Accept"[\s\S]*?<\/select>/);
	assert.ok(select, 'the export-format selector should be present');
	return Array.from(select[0].matchAll(/<option value=([^\s>]+) \?selected=(true|false)>/g))
		.filter((match) => match[2] === 'true')
		.map((match) => match[1]);
}

test('Export defaults to the configured N-Quads format over generic RDF/XML', () => {
	assert.deepEqual(selectedFormats(loadExportMarkup()), ['application/n-quads']);
});

test('an explicit Accept cookie takes precedence over the configured export format', () => {
	assert.deepEqual(selectedFormats(loadExportMarkup({ cookie: 'application/n-triples' })), ['application/n-triples']);
});

test('an N-Quads Accept cookie remains selected over a different configured export format', () => {
	assert.deepEqual(selectedFormats(loadExportMarkup({
		cookie: 'application/n-quads',
		configuredFormat: 'application/n-triples'
	})), ['application/n-quads']);
});

test('an explicit Accept URL parameter takes precedence over the cookie', () => {
	assert.deepEqual(selectedFormats(loadExportMarkup({
		search: '?Accept=application%2Fn-quads',
		cookie: 'application/n-triples',
		configuredFormat: 'application/n-triples'
	})), ['application/n-quads']);
});

test('the Export page sends a browser-local timestamp and uses it for all compression choices', () => {
	const localDates = [new Date(2026, 11, 9, 8, 4, 5), new Date(2026, 11, 10, 0, 0, 1)];
	for (const [compression, suffix] of [['none', '.nq'], ['gzip', '.nq.gz'], ['zip', '.zip']]) {
		let dateIndex = 0;
		const markup = loadExportMarkup({
			search: '?compression=' + compression,
			browserDate: function () { return localDates[dateIndex++]; },
			onRender(template) {
				const submit = exportSubmit(template);
				assert.equal(typeof submit, 'function');
				const input = {};
				const filename = {};
				const zipHelp = {};
				submit({ currentTarget: {
					elements: { namedItem: (name) => name === 'export-timestamp' && input },
					querySelector: (selector) => selector === '.export-file-name' ? filename : zipHelp
				} });
				assert.equal(input.value, '2026-12-10T00-00-01');
				assert.equal(filename.textContent, 'repo-1-2026-12-10T00-00-01' + suffix);
				if (compression === 'zip') {
					assert.match(zipHelp.textContent, /repo-1-2026-12-10T00-00-01[.]nq/);
				}
			}
		});
		assert.ok(markup.includes('name="export-timestamp" value=2026-12-09T08-04-05'));
		assert.ok(markup.includes('class="export-file-name" .textContent=repo-1-2026-12-09T08-04-05' + suffix + '></code>'));
	}
});

function exportSubmit(value) {
	if (Array.isArray(value)) {
		return value.map(exportSubmit).find(Boolean);
	}
	if (value && Array.isArray(value.strings) && Array.isArray(value.values)) {
		const index = value.strings.findIndex((part) => part.includes('id="export-form"') && part.endsWith('@submit='));
		return index >= 0 ? value.values[index] : exportSubmit(value.values);
	}
}
