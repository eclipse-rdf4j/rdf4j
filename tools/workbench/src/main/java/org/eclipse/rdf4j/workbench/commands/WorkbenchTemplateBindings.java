/*******************************************************************************
 * Copyright (c) 2026 Eclipse RDF4J contributors.
 *
 * All rights reserved. This program and the accompanying materials
 * are made available under the terms of the Eclipse Distribution License v1.0
 * which accompanies this distribution, and is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: BSD-3-Clause
 *******************************************************************************/
package org.eclipse.rdf4j.workbench.commands;

import java.io.IOException;
import java.io.StringReader;
import java.io.UncheckedIOException;
import java.net.URISyntaxException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.eclipse.rdf4j.common.net.ParsedIRI;
import org.eclipse.rdf4j.model.IRI;
import org.eclipse.rdf4j.model.Literal;
import org.eclipse.rdf4j.model.Model;
import org.eclipse.rdf4j.model.Statement;
import org.eclipse.rdf4j.model.Value;
import org.eclipse.rdf4j.model.ValueFactory;
import org.eclipse.rdf4j.model.impl.LinkedHashModel;
import org.eclipse.rdf4j.model.impl.SimpleValueFactory;
import org.eclipse.rdf4j.model.vocabulary.CONFIG;
import org.eclipse.rdf4j.model.vocabulary.XSD;
import org.eclipse.rdf4j.rio.RDFFormat;
import org.eclipse.rdf4j.rio.Rio;
import org.eclipse.rdf4j.workbench.commands.CreateTemplateConfig.Field;

/** Compiles trusted template text into object slots. Binding a form never parses Turtle. */
final class WorkbenchTemplateBindings {
	private static final ValueFactory VF = SimpleValueFactory.getInstance();
	private static final Pattern TOKEN = Pattern.compile("\\{%.*?%\\}");
	private static final Pattern INTEGER = Pattern.compile("[+-]?[0-9]+");

	private final Model constants;
	private final List<Binding> bindings;

	private WorkbenchTemplateBindings(Model constants, List<Binding> bindings) {
		this.constants = constants;
		this.bindings = List.copyOf(bindings);
	}

	static WorkbenchTemplateBindings compile(String template, List<Field> fields) {
		Map<String, Field> byName = new LinkedHashMap<>();
		fields.forEach(field -> byName.put(field.getName(), field));

		// A prefixed name is legal as a bare Turtle object, and its spelling is also inert in both
		// a literal and an IRI. Rio then tells us which kind of RDF term contains each marker.
		String prefix;
		do {
			prefix = "workbench" + UUID.randomUUID().toString().replace("-", "");
		} while (template.contains(prefix));
		String namespace = "urn:rdf4j:workbench:parameter:" + prefix + ":";
		Pattern markers = Pattern.compile(Pattern.quote(prefix + ":") + "slot([0-9]+)z");
		Pattern bareMarkers = Pattern.compile(Pattern.quote(namespace) + "slot([0-9]+)z");
		List<Field> occurrences = new ArrayList<>();
		StringBuilder source = new StringBuilder(template.length());
		source.append("@prefix ").append(prefix).append(": <").append(namespace).append("> .\n");
		Matcher tokens = TOKEN.matcher(template);
		while (tokens.find()) {
			String name = tokens.group().substring(2, tokens.group().length() - 2).split("\\|", 2)[0].trim();
			Field field = byName.get(name);
			if (field == null) {
				throw new IllegalArgumentException("Unknown repository template field: " + name);
			}
			tokens.appendReplacement(source, prefix + ":slot" + occurrences.size() + "z");
			occurrences.add(field);
		}
		tokens.appendTail(source);

		Model parsed;
		try {
			parsed = Rio.parse(new StringReader(source.toString()), CONFIG.NAMESPACE, RDFFormat.TURTLE);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
		Model constants = new LinkedHashModel();
		for (var ns : parsed.getNamespaces()) {
			if (!prefix.equals(ns.getPrefix())) {
				constants.setNamespace(ns);
			}
		}

		boolean[] seen = new boolean[occurrences.size()];
		List<Binding> bindings = new ArrayList<>();
		for (Statement statement : parsed) {
			if (hasMarker(statement.getSubject(), prefix) || hasMarker(statement.getPredicate(), prefix)
					|| hasMarker(statement.getContext(), prefix)) {
				throw new IllegalArgumentException("Repository template fields must bind statement objects");
			}
			Value object = statement.getObject();
			if (!hasMarker(object, prefix)) {
				constants.add(statement);
				continue;
			}
			String lexical = object.stringValue();
			Matcher bare = bareMarkers.matcher(lexical);
			if (object instanceof IRI && bare.matches()) {
				Field field = fieldAt(bare, occurrences, seen);
				Kind kind = Kind.ofBareDefault(field);
				bindings.add(new Binding(statement, kind, List.of(Part.of(field))));
				continue;
			}
			Matcher parts = markers.matcher(lexical);
			List<Part> segments = new ArrayList<>();
			int start = 0;
			while (parts.find()) {
				segments.add(new Part(lexical.substring(start, parts.start()), null));
				segments.add(Part.of(fieldAt(parts, occurrences, seen)));
				start = parts.end();
			}
			if (start == 0 || (!(object instanceof Literal) && !(object instanceof IRI))) {
				throw new IllegalArgumentException("Unsupported repository template object placeholder");
			}
			segments.add(new Part(lexical.substring(start), null));
			bindings.add(new Binding(statement, object instanceof IRI ? Kind.IRI : Kind.LITERAL, segments));
		}
		for (int i = 0; i < seen.length; i++) {
			if (!seen[i]) {
				throw new IllegalArgumentException("Repository template field has no object slot: "
						+ occurrences.get(i).getName());
			}
		}
		return new WorkbenchTemplateBindings(constants, bindings);
	}

	private static boolean hasMarker(Value value, String prefix) {
		if (value instanceof Literal literal && literal.getDatatype().stringValue().contains(prefix)) {
			throw new IllegalArgumentException("Repository template fields cannot select literal datatypes");
		}
		return value != null && value.stringValue().contains(prefix);
	}

	private static Field fieldAt(Matcher marker, List<Field> occurrences, boolean[] seen) {
		int index = Integer.parseInt(marker.group(1));
		if (index >= seen.length || seen[index]) {
			throw new IllegalArgumentException("Ambiguous repository template field occurrence");
		}
		seen[index] = true;
		return occurrences.get(index);
	}

	Model bind(Map<String, String> values) {
		Model graph = new LinkedHashModel(constants.getNamespaces(), constants);
		for (Binding binding : bindings) {
			Value value = binding.value(values);
			if (value != null) {
				Statement slot = binding.statement();
				graph.add(slot.getSubject(), slot.getPredicate(), value, slot.getContext());
			}
		}
		return graph;
	}

	private enum Kind {
		LITERAL,
		IRI,
		INTEGER,
		BOOLEAN;

		private static Kind ofBareDefault(Field field) {
			String value = field.getDefaultValue();
			if ("true".equals(value) || "false".equals(value)) {
				return BOOLEAN;
			}
			if (WorkbenchTemplateBindings.INTEGER.matcher(value).matches()) {
				return INTEGER;
			}
			throw new IllegalArgumentException("Unsupported bare repository template field: " + field.getName());
		}
	}

	private record Part(String text, Field field) {
		private static Part of(Field field) {
			return field.isReadonly() ? new Part(field.getDefaultValue(), null) : new Part("", field);
		}
	}

	private record Binding(Statement statement, Kind kind, List<Part> parts) {
		private Binding {
			parts = List.copyOf(parts);
		}

		Value value(Map<String, String> submitted) {
			StringBuilder lexical = new StringBuilder();
			List<String> fields = new ArrayList<>();
			for (Part part : parts) {
				Field field = part.field();
				if (field == null) {
					lexical.append(part.text());
				} else {
					String value = submitted.get(field.getName());
					if (field.isUnsettable() && CreateTemplateConfig.UNSET_VALUE.equals(value)) {
						return null;
					}
					fields.add(field.getName());
					lexical.append(value == null ? field.getDefaultValue() : value);
				}
			}

			String text = lexical.toString();
			return switch (kind) {
			case LITERAL -> {
				Literal literal = (Literal) statement.getObject();
				yield literal.getLanguage()
						.map(language -> VF.createLiteral(text, language))
						.orElseGet(() -> VF.createLiteral(text, literal.getDatatype()));
			}
			case IRI -> iri(text, fields);
			case INTEGER -> {
				try {
					if (!WorkbenchTemplateBindings.INTEGER.matcher(text).matches()) {
						throw new NumberFormatException();
					}
					Long.parseLong(text);
				} catch (NumberFormatException e) {
					throw invalid(fields, "a signed 64-bit integer");
				}
				yield VF.createLiteral(text, XSD.INTEGER);
			}
			case BOOLEAN -> {
				if (!"true".equals(text) && !"false".equals(text)) {
					throw invalid(fields, "'true' or 'false'");
				}
				yield VF.createLiteral("true".equals(text));
			}
			};
		}
	}

	private static IRI iri(String text, List<String> fields) {
		// A blank endpoint is written as <> by the trusted built-in template and Rio
		// previously resolved it against this base. Retain that default graph.
		if (text.isEmpty()) {
			return VF.createIRI(CONFIG.NAMESPACE);
		}
		try {
			if (new ParsedIRI(text).isAbsolute()) {
				return VF.createIRI(text);
			}
		} catch (URISyntaxException e) {
			// Report the field, not its submitted contents.
		}
		throw invalid(fields, "an absolute IRI");
	}

	private static IllegalArgumentException invalid(List<String> fields, String expected) {
		return new IllegalArgumentException("Expected " + expected + " for " + String.join(", ", fields));
	}
}
