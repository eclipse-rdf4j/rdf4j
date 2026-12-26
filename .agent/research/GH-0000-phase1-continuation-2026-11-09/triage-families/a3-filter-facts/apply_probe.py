p='/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-5bPeTt/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad/trees/triage-a3/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/NativeSealedProjection.java'
s=open(p).read()
helper='''
	static final boolean FILTER_PROBE = Boolean.getBoolean("triage.filterProbe");
	static final boolean FILTER_SHAPE_LOG = Boolean.getBoolean("triage.filterShapeLog");

	private static final java.util.Set<Class<?>> PROBE_OK = java.util.Set.of(org.eclipse.rdf4j.query.algebra.ValueConstant.class,
			org.eclipse.rdf4j.query.algebra.Compare.class, org.eclipse.rdf4j.query.algebra.SameTerm.class,
			org.eclipse.rdf4j.query.algebra.And.class, org.eclipse.rdf4j.query.algebra.Or.class,
			org.eclipse.rdf4j.query.algebra.Not.class, org.eclipse.rdf4j.query.algebra.Bound.class,
			org.eclipse.rdf4j.query.algebra.Str.class, org.eclipse.rdf4j.query.algebra.Lang.class,
			org.eclipse.rdf4j.query.algebra.Datatype.class, org.eclipse.rdf4j.query.algebra.IsURI.class,
			org.eclipse.rdf4j.query.algebra.IsLiteral.class, org.eclipse.rdf4j.query.algebra.IsBNode.class,
			org.eclipse.rdf4j.query.algebra.IsNumeric.class, org.eclipse.rdf4j.query.algebra.MathExpr.class,
			org.eclipse.rdf4j.query.algebra.Regex.class);

	/** Probe only: a pure condition over assured names of the argument domain. */
	private static boolean probeCondition(org.eclipse.rdf4j.query.algebra.Filter filter, Map<String, Integer> slots,
			long assured) {
		boolean[] ok = { filter.getRequiredInputBindingNames().isEmpty() };
		filter.getCondition().visit(new org.eclipse.rdf4j.query.algebra.helpers.AbstractQueryModelVisitor<RuntimeException>() {
			@Override
			protected void meetNode(org.eclipse.rdf4j.query.algebra.QueryModelNode node) {
				if (!ok[0]) {
					return;
				}
				boolean var = node instanceof org.eclipse.rdf4j.query.algebra.Var;
				if (!var && !PROBE_OK.contains(node.getClass())) {
					ok[0] = false;
					return;
				}
				if (var) {
					org.eclipse.rdf4j.query.algebra.Var v = (org.eclipse.rdf4j.query.algebra.Var) node;
					if (!v.hasValue()) {
						Integer slot = slots.get(v.getName());
						if (slot == null || (assured & 1L << slot) == 0L) {
							ok[0] = false;
							return;
						}
					}
				}
				super.meetNode(node);
			}
		});
		return ok[0];
	}

	static String describe(SlotPlan plan) {
		if (plan == null)
			return "null";
		StringBuilder b = new StringBuilder(plan.getClass().getSimpleName());
		if (plan instanceof FilterPlan f) {
			b.append("[filter=").append(f.filter.getClass().getSimpleName()).append(",mask=")
					.append(Long.toBinaryString(f.filterMask)).append(",termKindFilter=").append(f.termKindFilter != null)
					.append("](").append(describe(f.arg)).append(')');
		} else if (plan instanceof MultiJoinPlan m) {
			b.append("[filters=");
			for (MaskedFilter mf : m.filters)
				b.append(mf.filter.getClass().getSimpleName()).append("/mask=").append(Long.toBinaryString(mf.mask))
						.append(";");
			b.append("](");
			for (SlotPlan c : m.children)
				b.append(describe(c)).append(',');
			b.append(')');
		} else if (plan instanceof PatternPlan p) {
			b.append("[range=").append(p.range).append(']');
		} else if (plan instanceof ExtensionPlan e) {
			b.append('(').append(describe(e.arg)).append(')');
		} else if (plan instanceof JoinPlan j) {
			b.append('(').append(describe(j.left)).append(',').append(describe(j.right)).append(')');
		} else if (plan instanceof LeftJoinPlan l) {
			b.append('(').append(describe(l.left)).append(',').append(describe(l.right)).append(')');
		} else if (plan instanceof UnionPlan u) {
			b.append('(').append(describe(u.left)).append(',').append(describe(u.right)).append(')');
		}
		return b.toString();
	}
'''
i=s.index('	private static String[] namesFor(NativeRowsStep rows)')
s=s[:i]+helper+'\n'+s[i:]
def rep(old,new):
    global s
    assert old in s, old[:60]
    s=s.replace(old,new,1)
rep('''			TupleExpr left, right;
			if (type == Join.class) {''','''			if (FILTER_PROBE && type == org.eclipse.rdf4j.query.algebra.Filter.class) {
				org.eclipse.rdf4j.query.algebra.Filter filter = (org.eclipse.rdf4j.query.algebra.Filter) node;
				if (!visit.after) {
					pending.push(new Visit(node, true));
					pending.push(new Visit(filter.getArg(), false));
					continue;
				}
				Domain input = domains.get(filter.getArg());
				if (!probeCondition(filter, slots, input.assured))
					return null;
				domains.put(node, input);
				continue;
			}
			TupleExpr left, right;
			if (type == Join.class) {''')
rep('''					} else if (!(node instanceof PatternPlan) && node != EmptyPlan.INSTANCE''','''					} else if (FILTER_PROBE && node instanceof FilterPlan fp) {
						pending.push(new PhysicalVisit(fp.arg, false));
					} else if (!(node instanceof PatternPlan) && node != EmptyPlan.INSTANCE''')
rep('''				} else if (node instanceof JoinPlan join) {
					possible = proof.possible.get(join.left) | proof.possible.get(join.right);''','''				} else if (FILTER_PROBE && node instanceof FilterPlan fp) {
					possible = proof.possible.get(fp.arg);
				} else if (node instanceof JoinPlan join) {
					possible = proof.possible.get(join.left) | proof.possible.get(join.right);''')
rep('''				if (pattern.range != null || pattern.hasEntryDependentFields())
					return false;''','''				if (pattern.range != null && !FILTER_PROBE || pattern.hasEntryDependentFields())
					return false;''')
rep('''				if (multi.filters.length != 0)
					return false;''','''				if (multi.filters.length != 0 && !FILTER_PROBE)
					return false;''')
rep('''			} else if (node instanceof JoinPlan join) {
				pending.push(new PlanFrame(join.right, input | physical.possible.get(join.left)));''','''			} else if (FILTER_PROBE && node instanceof FilterPlan fp) {
				pending.push(new PlanFrame(fp.arg, input));
			} else if (node instanceof JoinPlan join) {
				pending.push(new PlanFrame(join.right, input | physical.possible.get(join.left)));''')
rep('''		if (!(compiled instanceof NativeRowsStep rows) || !completeRows(rows, proof, inputs)''','''		if (FILTER_SHAPE_LOG) {
			System.err.println("TRIAGE-SHAPE compiled=" + (compiled == null ? "null" : compiled.getClass().getSimpleName())
					+ (compiled instanceof NativeRowsStep nr ? " tree=" + describe(nr.arg) : ""));
		}
		if (!(compiled instanceof NativeRowsStep rows) || !completeRows(rows, proof, inputs)''')
open(p,'w').write(s)
print('ok')
