const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { installDetailDisclosureTemplateRuntime } = require('./workbench-detail-disclosure-runtime.js');

const scripts = require('./workbench-scripts.js').compiledScriptsDir();

/** The formats the Export servlet describes; the default-format tests leave them out to use the Info format list. */
const EXPORT_FORMATS = [
	{ value: 'application/n-quads', label: 'N-Quads', extension: 'nq', graphs: true },
	{ value: 'application/n-triples', label: 'N-Triples', extension: 'nt', graphs: false },
	{ value: 'application/rdf+xml', label: 'RDF/XML', extension: 'rdf', graphs: false }
];

function loadExportMarkup({ search = '', cookie = '', configuredFormat = 'application/n-quads', browserDate = Date,
	repositoryId = 'repo-1', metadata = {}, rendered = [], onRender } = {}) {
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
		render(template) { rendered.push(template); }
	};
	const template = context.workbench.views.pageTemplate({
		viewId: 'export', vars: [], rows: [], metadata
	}, {
		basePath: '/workbench',
		repositoryId,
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

test('the Export page names a portable file from the server prefix and a browser-local timestamp', () => {
	const localDates = [new Date(2026, 11, 9, 8, 4, 5), new Date(2026, 11, 10, 0, 0, 1)];
	for (const [compression, suffix] of [['none', '.nq'], ['gzip', '.nq.gz'], ['zip', '.zip']]) {
		let dateIndex = 0;
		let submit;
		const rendered = [];
		const markup = loadExportMarkup({
			search: '?compression=' + compression,
			repositoryId: '../Données liées.v2',
			metadata: { 'export-formats': EXPORT_FORMATS, 'export-file-prefix': 'Donnees-liees-v2' },
			browserDate: function () { return localDates[Math.min(dateIndex++, localDates.length - 1)]; },
			rendered,
			onRender(template) { submit = exportSubmit(template); }
		});
		const initial = 'Donnees-liees-v2-2026-12-09T08-04-05';
		assert.ok(markup.includes('name="export-timestamp" value=' + initial.slice(-19)), compression);
		assert.equal(exportFileName(markup), initial + suffix, compression);
		const buttonStart = markup.indexOf('<button type="submit" name="action" value="download"');
		const button = markup.substring(buttonStart, markup.indexOf('</button>', buttonStart));
		assert.match(button, /aria-describedby="export-file-name-note"/, compression);
		assert.match(button, /<span>Download<\/span>$/, 'the file name sits beside the button, not in its label');
		if (compression === 'zip') {
			assert.ok(markup.includes('A .zip archive with ' + initial + '.nq inside.'));
		}

		// Submitting re-renders the form before the browser reads its fields, so Lit owns every node it changes.
		assert.equal(typeof submit, 'function');
		submit({ currentTarget: { closest: (selector) => selector === '.workbench-outlet' ? {} : null } });
		assert.equal(rendered.length, 1, compression);
		const submitted = flatten(rendered[0]);
		const atSubmit = 'Donnees-liees-v2-2026-12-10T00-00-01';
		assert.ok(submitted.includes('name="export-timestamp" value=' + atSubmit.slice(-19)), compression);
		assert.equal(exportFileName(submitted), atSubmit + suffix, compression);
		if (compression === 'zip') {
			assert.ok(submitted.includes('A .zip archive with ' + atSubmit + '.nq inside.'));
		}
	}
});

test('the Export page names its file export when the server sends no prefix', () => {
	const markup = loadExportMarkup({ repositoryId: 'repo with spaces', metadata: { 'export-formats': EXPORT_FORMATS } });
	assert.match(exportFileName(markup), /^export-[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}-[0-9]{2}-[0-9]{2}[.]nq[.]gz$/);
});

function exportFileName(markup) {
	const name = markup.match(/<p id="export-file-name-note"[^>]*>Saves as <code\s+class="export-file-name">([^<]*)<\/code><\/p>/);
	assert.ok(name, 'the file name note should name the download');
	return name[1];
}

function exportSubmit(value) {
	if (Array.isArray(value)) {
		return value.map(exportSubmit).find(Boolean);
	}
	if (value && Array.isArray(value.strings) && Array.isArray(value.values)) {
		const index = value.strings.findIndex((part) => part.includes('id="export-form"') && part.endsWith('@submit='));
		return index >= 0 ? value.values[index] : exportSubmit(value.values);
	}
}
