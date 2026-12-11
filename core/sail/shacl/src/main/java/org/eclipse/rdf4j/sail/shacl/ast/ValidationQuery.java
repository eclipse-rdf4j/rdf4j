/*******************************************************************************
 * Copyright (c) 2021 Eclipse RDF4J contributors.
 *
 * All rights reserved. This program and the accompanying materials
 * are made available under the terms of the Eclipse Distribution License v1.0
 * which accompanies this distribution, and is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: BSD-3-Clause
 *******************************************************************************/

package org.eclipse.rdf4j.sail.shacl.ast;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.eclipse.rdf4j.common.iteration.CloseableIteration;
import org.eclipse.rdf4j.common.iteration.ConvertingIteration;
import org.eclipse.rdf4j.common.iteration.EmptyIteration;
import org.eclipse.rdf4j.common.iteration.LookAheadIteration;
import org.eclipse.rdf4j.model.Namespace;
import org.eclipse.rdf4j.model.Resource;
import org.eclipse.rdf4j.model.Value;
import org.eclipse.rdf4j.query.BindingSet;
import org.eclipse.rdf4j.query.impl.EmptyBindingSet;
import org.eclipse.rdf4j.sail.SailConnection;
import org.eclipse.rdf4j.sail.shacl.ast.StatementMatcher.Variable;
import org.eclipse.rdf4j.sail.shacl.ast.constraintcomponents.ConstraintComponent;
import org.eclipse.rdf4j.sail.shacl.ast.planNodes.EmptyNode;
import org.eclipse.rdf4j.sail.shacl.ast.planNodes.PlanNode;
import org.eclipse.rdf4j.sail.shacl.ast.planNodes.Select;
import org.eclipse.rdf4j.sail.shacl.ast.planNodes.SequentialPrefetchPlanNode;
import org.eclipse.rdf4j.sail.shacl.ast.planNodes.SparqlConstraintResultMapper;
import org.eclipse.rdf4j.sail.shacl.ast.planNodes.ValidationTuple;
import org.eclipse.rdf4j.sail.shacl.results.ValidationResult;

public class ValidationQuery {

	private final Set<Namespace> namespaces = new HashSet<>();
	private ValidationResultGenerator validationResultGenerator;
	private String query;
	private ConstraintComponent.Scope scope;
	private ConstraintComponent.Scope scope_validationReport;

	private final List<Variable<Value>> variables;

	private int targetIndex;
	private int valueIndex;

	private boolean propertyShapeWithValue;
	private boolean propertyShapeWithValue_validationReport;

	private int targetIndex_validationReport;
	private int valueIndex_validationReport;

	private ConstraintComponent constraintComponent;
	private ConstraintComponent constraintComponent_validationReport;

	private Severity severity;
	private Shape shape;
	private List<Variable<?>> extraVariables = List.of();

	// NEW: if non-null, this ValidationQuery is a composite of independently
	// executable members, rather than a single leaf SPARQL query. When
	// non-null, `query`/`namespaces` on *this* object are not used to build
	// an executable query - execution is delegated to the members.
	private List<ValidationQuery> unionMembers;

	// if non-null, the query selects the targets only and the sh:select query is evaluated once for each target
	private String perTargetSelect;
	private SparqlConstraintResultMapper perTargetResultMapper;
	// the variable that holds the node that the sh:select query is evaluated for, which is independent of the
	// variables that are used when reporting the violation for an enclosing shape
	private String perTargetVariable;

	public ValidationQuery(Collection<Namespace> namespaces, String query, List<Variable<Value>> targets,
			Variable<Value> value,
			ConstraintComponent.Scope scope, ConstraintComponent constraintComponent, Severity severity,
			Shape shape) {

		this.namespaces.addAll(namespaces);
		this.query = query;

		var variables = new ArrayList<>(targets);
		if (value != null) {
			variables.add(value);
		}
		this.variables = Collections.unmodifiableList(variables);
		if (scope == ConstraintComponent.Scope.propertyShape) {
			targetIndex = targets.size() - 1;
			if (value != null) {
				propertyShapeWithValue = true;
				valueIndex = variables.size() - 1;
				assert constraintComponent == null
						|| constraintComponent.getConstraintComponent().producesValidationResultValue();
			} else {
				propertyShapeWithValue = false;
				valueIndex = variables.size();
				assert constraintComponent == null
						|| !constraintComponent.getConstraintComponent().alwaysProducesValidationResultValue();
			}
		} else {
			targetIndex = variables.size() - 1;
			valueIndex = variables.size() - 1;
		}

		this.scope = scope;
		this.constraintComponent = constraintComponent;
		this.severity = severity;
		this.shape = shape;
		this.validationResultGenerator = new ValidationResultGenerator();

	}

	public ValidationQuery(Set<Namespace> namespaces, String query, ConstraintComponent.Scope scope,
			List<Variable<Value>> variables,
			int targetIndex, int valueIndex) {
		this.namespaces.addAll(namespaces);
		this.query = query;
		this.scope = scope;
		this.variables = Collections.unmodifiableList(variables);
		this.targetIndex = targetIndex;
		this.valueIndex = valueIndex;
		this.validationResultGenerator = new ValidationResultGenerator();
	}

	// NEW: composite constructor. Shares the same "shape" metadata (variables,
	// indices, scope) that the old textual union() computed, but does not
	// carry an executable `query` string - execution happens per-member.
	private ValidationQuery(ConstraintComponent.Scope scope, List<Variable<Value>> variables,
			int targetIndex, int valueIndex, List<ValidationQuery> unionMembers) {
		this.query = null;
		this.scope = scope;
		this.variables = Collections.unmodifiableList(variables);
		this.targetIndex = targetIndex;
		this.valueIndex = valueIndex;
		this.unionMembers = unionMembers;
		this.validationResultGenerator = new ValidationResultGenerator();
	}

	/**
	 * Combines two ValidationQuery objects so that, at execution time, each is run as its own SPARQL query and the
	 * results are merged in Java, instead of being concatenated into a single SPARQL {@code UNION}.
	 * <p>
	 * This preserves the same set of result rows as the old textual-UNION approach, but avoids re-evaluating shared
	 * subpatterns (e.g. a large target-class filter) once per branch inside a single query plan.
	 *
	 * @param a              The first ValidationQuery.
	 * @param b              The second ValidationQuery.
	 * @param skipValueCheck Skips checks that the two ValidationQuery object are using the same value. This is useful
	 *                       if the ValidationQuery is guaranteed to not use the current value because
	 *                       {@link #shiftToNodeShape()} or {@link #popTargetChain()} will always called on the returned
	 *                       ValidationQuery
	 * @return
	 */
	public static ValidationQuery union(ValidationQuery a, ValidationQuery b, boolean skipValueCheck) {
		if (a == Deactivated.instance) {
			return b;
		}
		if (b == Deactivated.instance) {
			return a;
		}

		assert a.getTargetVariable(false).equals(b.getTargetVariable(false));
		assert skipValueCheck || !a.propertyShapeWithValue || !b.propertyShapeWithValue
				|| a.getValueVariable(false).equals(b.getValueVariable(false));
		assert a.scope != ConstraintComponent.Scope.nodeShape || a.valueIndex == a.targetIndex;
		assert b.scope != ConstraintComponent.Scope.nodeShape || b.valueIndex == b.targetIndex;
		assert a.scope == b.scope;
		assert a.targetIndex == b.targetIndex;
		assert a.valueIndex == b.valueIndex;

		// Flatten: if either side is already a composite, absorb its members
		// instead of nesting, so N-way folds (as in the .reduce(...) call
		// site) produce one flat list rather than a left-leaning tree.
		List<ValidationQuery> members = new ArrayList<>();
		if (a.unionMembers != null) {
			members.addAll(a.unionMembers);
		} else {
			members.add(a);
		}
		if (b.unionMembers != null) {
			members.addAll(b.unionMembers);
		} else {
			members.add(b);
		}

		var variables = a.variables.size() >= b.variables.size() ? a.variables
				: b.variables;

		if (a.propertyShapeWithValue || a.scope == ConstraintComponent.Scope.nodeShape) {
			assert a.variables.size() > a.valueIndex;
			return new ValidationQuery(a.scope, variables.subList(0, a.valueIndex + 1),
					a.targetIndex, a.valueIndex, members);
		} else {
			assert a.variables.size() >= a.valueIndex;
			return new ValidationQuery(a.scope, a.variables.subList(0, a.valueIndex),
					a.targetIndex, a.valueIndex, members);
		}
	}

	/**
	 * Evaluates SPARQL select queries, optionally with pre-bound variables.
	 */
	@FunctionalInterface
	public interface QueryExecutor {
		CloseableIteration<? extends BindingSet> evaluate(String query, BindingSet bindings);
	}

	/**
	 * Marks this query as selecting only the targets of a SPARQL constraint. The sh:select query is evaluated once for
	 * each target, with the variables pre-bound as described by the mapper, and each result row is a violation. This
	 * can only be evaluated with {@link #evaluate(QueryExecutor, Resource[], Resource[])}.
	 *
	 * @param targetVariable the name of the variable in this query that holds the node to bind to $this
	 */
	public ValidationQuery withPerTargetSelect(String select, SparqlConstraintResultMapper resultMapper,
			String targetVariable) {
		assert unionMembers == null;
		this.perTargetSelect = select;
		this.perTargetResultMapper = resultMapper;
		this.perTargetVariable = targetVariable;
		return this;
	}

	/**
	 * The graph pattern of this query, without the surrounding SELECT, so that it can be embedded in other queries,
	 * e.g. in an EXISTS block. A composite query is returned as a UNION of its members.
	 *
	 * @throws ShaclUnsupportedException if this query can not be expressed as a single graph pattern
	 */
	public String getPatternBody() {
		if (perTargetSelect != null) {
			throw new ShaclUnsupportedException("A SPARQL constraint can not be expressed as a single graph pattern");
		}
		if (unionMembers != null) {
			return unionMembers.stream()
					.map(ValidationQuery::getPatternBody)
					.map(body -> "{\n" + body + "\n}")
					.collect(Collectors.joining("\nUNION\n"));
		}
		return query;
	}

	/**
	 * The namespaces that are used by the graph pattern, see {@link #getPatternBody()}.
	 */
	public Set<Namespace> getNamespaces() {
		if (unionMembers != null) {
			return unionMembers.stream()
					.flatMap(member -> member.getNamespaces().stream())
					.collect(Collectors.toSet());
		}
		return Collections.unmodifiableSet(namespaces);
	}

	public String getQuery() {
		if (unionMembers != null) {
			// Debug/logging aid only - this is not one executable query anymore.
			return unionMembers.stream()
					.map(ValidationQuery::getQuery)
					.collect(Collectors.joining("\n-- (executed as a separate query, merged in Java) --\n"));
		}
		return query;
	}

	public PlanNode getValidationPlan(SailConnection baseConnection, Resource[] dataGraph,
			Resource[] shapesGraphs, boolean includeInferredStatements) {

		if (unionMembers != null) {
			SequentialPrefetchPlanNode node = new SequentialPrefetchPlanNode(unionMembers.size());
			for (ValidationQuery m : unionMembers) {
				node.addDelegate(
						m.getValidationPlan(baseConnection, dataGraph, shapesGraphs, includeInferredStatements));
			}
			return node;
		}

		if (perTargetSelect != null) {
			throw new UnsupportedOperationException("A SPARQL constraint can not be validated with a single query");
		}

		assert query != null;
		assert shape != null;
		assert scope_validationReport != null;

		String fullQueryString = getFullQueryString();

		Select select = new Select(baseConnection, fullQueryString, getTupleMapper(dataGraph, shapesGraphs),
				dataGraph, includeInferredStatements);

		return select;

	}

	/**
	 * Evaluates this query without any Sail by handing the generated SPARQL string(s) to a caller supplied executor,
	 * e.g. one that runs the query on a RepositoryConnection. Composite queries are evaluated member by member.
	 *
	 * @param queryExecutor executes a SPARQL select query, with optional pre-bound variables, and returns its bindings
	 * @param dataGraph     the data graph(s) that the validation tuples refer to
	 * @param shapesGraphs  the shapes graph(s) that are recorded in the validation results
	 * @return lazily evaluated validation tuples, one per violation
	 */
	public CloseableIteration<? extends ValidationTuple> evaluate(QueryExecutor queryExecutor, Resource[] dataGraph,
			Resource[] shapesGraphs) {

		if (unionMembers != null) {
			Iterator<ValidationQuery> members = unionMembers.iterator();
			return new LookAheadIteration<ValidationTuple>() {

				private CloseableIteration<? extends ValidationTuple> current;

				@Override
				protected ValidationTuple getNextElement() {
					while (true) {
						if (current == null) {
							if (!members.hasNext()) {
								return null;
							}
							current = members.next().evaluate(queryExecutor, dataGraph, shapesGraphs);
						}
						if (current.hasNext()) {
							return current.next();
						}
						current.close();
						current = null;
					}
				}

				@Override
				protected void handleClose() {
					if (current != null) {
						current.close();
					}
				}
			};
		}

		if (perTargetSelect != null) {
			return evaluatePerTarget(queryExecutor, dataGraph);
		}

		assert query != null;
		assert shape != null;
		assert scope_validationReport != null;

		Function<BindingSet, ValidationTuple> mapper = getTupleMapper(dataGraph, shapesGraphs);

		return new ConvertingIteration<BindingSet, ValidationTuple>(
				queryExecutor.evaluate(getFullQueryString(), EmptyBindingSet.getInstance())) {
			@Override
			protected ValidationTuple convert(BindingSet bindings) {
				return mapper.apply(bindings);
			}
		};
	}

	private CloseableIteration<? extends ValidationTuple> evaluatePerTarget(QueryExecutor queryExecutor,
			Resource[] dataGraph) {

		CloseableIteration<? extends BindingSet> targets = queryExecutor.evaluate(getPerTargetQueryString(),
				EmptyBindingSet.getInstance());

		return new LookAheadIteration<ValidationTuple>() {

			private ValidationTuple currentTarget;
			private CloseableIteration<? extends BindingSet> currentResults;

			@Override
			protected ValidationTuple getNextElement() {
				while (true) {
					if (currentResults == null) {
						if (!targets.hasNext()) {
							return null;
						}
						currentTarget = perTargetResultMapper.createTarget(
								targets.next().getValue(perTargetVariable), dataGraph);
						currentResults = queryExecutor.evaluate(perTargetSelect,
								perTargetResultMapper.createBindings(currentTarget));
					}
					if (currentResults.hasNext()) {
						return perTargetResultMapper.map(currentResults.next(), currentTarget);
					}
					currentResults.close();
					currentResults = null;
				}
			}

			@Override
			protected void handleClose() {
				try {
					targets.close();
				} finally {
					if (currentResults != null) {
						currentResults.close();
					}
				}
			}
		};
	}

	private String getPerTargetQueryString() {
		return ShaclPrefixParser.toSparqlPrefixes(namespaces) + "\nSELECT DISTINCT ?" + perTargetVariable
				+ " WHERE {\n" + query + "\n}";
	}

	private ValidationTuple getTargetTuple(BindingSet bindings, Resource[] dataGraph) {
		if (scope_validationReport == ConstraintComponent.Scope.propertyShape) {
			if (propertyShapeWithValue_validationReport) {
				return new ValidationTuple(bindings.getValue(getTargetVariable(true)),
						bindings.getValue(getValueVariable(true)),
						scope_validationReport, true, dataGraph);
			}
			return new ValidationTuple(bindings.getValue(getTargetVariable(true)),
					scope_validationReport, false, dataGraph);
		}
		return new ValidationTuple(bindings.getValue(getTargetVariable(true)),
				scope_validationReport, true, dataGraph);
	}

	private Function<BindingSet, ValidationTuple> getTupleMapper(Resource[] dataGraph, Resource[] shapesGraphs) {
		return bindings -> {

			var validationResultFunction = validationResultGenerator.getValidationTupleValidationResultFunction(this,
					shapesGraphs, bindings);

			return getTargetTuple(bindings, dataGraph).addValidationResult(validationResultFunction);

		};
	}

	public static class ValidationResultGenerator {

		public Function<ValidationTuple, ValidationResult> getValidationTupleValidationResultFunction(
				ValidationQuery validationQuery, Resource[] shapesGraphs, BindingSet bindings) {
			return t -> new ValidationResult(t.getActiveTarget(), t.getValue(), validationQuery.shape,
					validationQuery.constraintComponent_validationReport, validationQuery.severity, t.getScope(),
					t.getContexts(), shapesGraphs);
		}

	}

	public void setValidationResultGenerator(List<Variable<?>> extraVariables,
			ValidationResultGenerator validationResultGenerator) {
		if (unionMembers != null) {
			unionMembers.forEach(m -> m.setValidationResultGenerator(extraVariables, validationResultGenerator));
			return;
		}
		this.validationResultGenerator = validationResultGenerator;
		this.extraVariables = extraVariables;
	}

	private String getFullQueryString() {
		String extraVariablesString;
		if (!extraVariables.isEmpty()) {
			Optional<String> reduce = extraVariables.stream()
					.map(Variable::asSparqlVariable)
					.reduce((a, b) -> a + " " + b);
			if (reduce.isPresent()) {
				extraVariablesString = reduce.get() + " ";
			} else {
				extraVariablesString = "";
			}
		} else {
			extraVariablesString = "";
		}

		if (scope_validationReport == ConstraintComponent.Scope.propertyShape
				&& propertyShapeWithValue_validationReport) {

			return ShaclPrefixParser.toSparqlPrefixes(namespaces) + "\nSELECT DISTINCT " +
					"?" + getTargetVariable(true) + " " +
					"?" + getValueVariable(true) + " " +
					extraVariablesString +
					"WHERE {\n" + query + "\n}";

		} else {
			return ShaclPrefixParser.toSparqlPrefixes(namespaces) + "\nSELECT DISTINCT " +
					"?" + getTargetVariable(true) + " " +
					extraVariablesString +
					"WHERE {\n" + query + "\n}";
		}
	}

	private String getValueVariable(boolean forValidationReport) {
		if (forValidationReport) {
			return variables.get(valueIndex_validationReport).name;
		}
		assert scope != ConstraintComponent.Scope.propertyShape || propertyShapeWithValue;
		return variables.get(valueIndex).name;
	}

	private String getTargetVariable(boolean forValidationReport) {
		if (forValidationReport) {
			return variables.get(targetIndex_validationReport).name;
		}
		return variables.get(targetIndex).name;
	}

	public ValidationQuery withSeverity(Severity severity) {
		if (unionMembers != null) {
			unionMembers.forEach(m -> m.withSeverity(severity));
			return this;
		}
		this.severity = severity;
		return this;
	}

	public ValidationQuery withShape(Shape shape) {
		if (unionMembers != null) {
			unionMembers.forEach(m -> m.withShape(shape));
			return this;
		}
		this.shape = shape;
		return this;
	}

	public void popTargetChain() {
		assert scope == ConstraintComponent.Scope.propertyShape;
		this.propertyShapeWithValue = true;
		targetIndex--;
		valueIndex--;
		if (unionMembers != null) {
			unionMembers.forEach(ValidationQuery::popTargetChain);
		}
	}

	public void shiftToNodeShape() {
		assert this.scope == ConstraintComponent.Scope.propertyShape;
		this.scope = ConstraintComponent.Scope.nodeShape;
		this.propertyShapeWithValue = false;
		valueIndex--;
		if (unionMembers != null) {
			unionMembers.forEach(ValidationQuery::shiftToNodeShape);
		}
	}

	public void shiftToPropertyShape() {
		assert this.scope == ConstraintComponent.Scope.nodeShape;
		this.scope = ConstraintComponent.Scope.propertyShape;
		this.propertyShapeWithValue = true;
		targetIndex--;
		if (unionMembers != null) {
			unionMembers.forEach(ValidationQuery::shiftToPropertyShape);
		}
	}

	public ValidationQuery withConstraintComponent(ConstraintComponent constraintComponent) {
		if (unionMembers != null) {
			unionMembers.forEach(m -> m.withConstraintComponent(constraintComponent));
			return this;
		}
		this.constraintComponent = constraintComponent;
		return this;
	}

	public void makeCurrentStateValidationReport() {
		valueIndex_validationReport = valueIndex;
		targetIndex_validationReport = targetIndex;
		scope_validationReport = scope;
		constraintComponent_validationReport = constraintComponent;
		propertyShapeWithValue_validationReport = propertyShapeWithValue;
		if (unionMembers != null) {
			unionMembers.forEach(ValidationQuery::makeCurrentStateValidationReport);
		}
	}

	public Shape getShape() {
		return shape;
	}

	public Severity getSeverity() {
		return severity;
	}

	public ConstraintComponent getConstraintComponent_validationReport() {
		return constraintComponent_validationReport;
	}

	// used for sh:deactivated
	public static class Deactivated extends ValidationQuery {

		private static final Deactivated instance = new Deactivated();

		private Deactivated() {
			super(List.of(), "", Collections.emptyList(), null, null, null, null, null);
		}

		public static Deactivated getInstance() {
			return instance;
		}

		@Override
		public PlanNode getValidationPlan(SailConnection baseConnection, Resource[] dataGraph,
				Resource[] shapesGraphs, boolean includeInferredStatements) {
			return EmptyNode.getInstance();
		}

		@Override
		public CloseableIteration<? extends ValidationTuple> evaluate(QueryExecutor queryExecutor,
				Resource[] dataGraph, Resource[] shapesGraphs) {
			return new EmptyIteration<>();
		}

		@Override
		public ValidationQuery withSeverity(Severity severity) {
			return this;
		}

		@Override
		public ValidationQuery withShape(Shape shape) {
			return this;
		}

		@Override
		public void popTargetChain() {
			// no-op;
		}

		@Override
		public void shiftToNodeShape() {
			// no-op;
		}

		@Override
		public void shiftToPropertyShape() {
			// no-op;
		}

		@Override
		public ValidationQuery withConstraintComponent(ConstraintComponent constraintComponent) {
			return this;
		}

		@Override
		public void makeCurrentStateValidationReport() {
			// no-op;
		}
	}
}
