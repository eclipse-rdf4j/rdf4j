import re,sys
P='/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-5bPeTt/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad/trees/triage-a3/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/NativeSealedProjection.java'
s=open(P).read()
def rep(old,new,count=1):
    global s
    assert s.count(old)>=1, old[:80]
    if count==1: assert s.count(old)==1,(s.count(old),old[:80])
    s=s.replace(old,new)
# helpers
helpers='''
	static final boolean OPT_LOG = Boolean.getBoolean("triage.optLog");
	static final boolean OPT_LET = Boolean.getBoolean("triage.optLet");
	static final boolean OPT_PROBE = Boolean.getBoolean("triage.optProbe");
	static final boolean OPT_NOLEX = Boolean.getBoolean("triage.optNoLex");

	private static void optLog(String m) {
		if (OPT_LOG) System.err.println("TRIAGE-OPT " + m);
	}

	private static boolean no(String why) {
		optLog("completeRows refuses: " + why);
		return false;
	}

	private static final java.util.Set<Class<?>> OPT_OK = java.util.Set.of(org.eclipse.rdf4j.query.algebra.ValueConstant.class,
			org.eclipse.rdf4j.query.algebra.Compare.class, org.eclipse.rdf4j.query.algebra.SameTerm.class,
			org.eclipse.rdf4j.query.algebra.And.class, org.eclipse.rdf4j.query.algebra.Or.class,
			org.eclipse.rdf4j.query.algebra.Not.class, org.eclipse.rdf4j.query.algebra.Bound.class,
			org.eclipse.rdf4j.query.algebra.Str.class, org.eclipse.rdf4j.query.algebra.Lang.class,
			org.eclipse.rdf4j.query.algebra.Datatype.class, org.eclipse.rdf4j.query.algebra.IsURI.class,
			org.eclipse.rdf4j.query.algebra.IsLiteral.class, org.eclipse.rdf4j.query.algebra.IsBNode.class,
			org.eclipse.rdf4j.query.algebra.IsNumeric.class, org.eclipse.rdf4j.query.algebra.MathExpr.class,
			org.eclipse.rdf4j.query.algebra.Regex.class);

	/** Probe: condition uses only whitelisted nodes; every non-constant Var must be in domain mask. */
	private static boolean optCondition(org.eclipse.rdf4j.query.algebra.ValueExpr condition, Map<String, Integer> slots,
			long domain, boolean namesOnly) {
		boolean[] ok = { true };
		condition.visit(new org.eclipse.rdf4j.query.algebra.helpers.AbstractQueryModelVisitor<RuntimeException>() {
			@Override
			protected void meetNode(org.eclipse.rdf4j.query.algebra.QueryModelNode node) {
				if (!ok[0]) return;
				boolean var = node instanceof org.eclipse.rdf4j.query.algebra.Var;
				if (!var && !OPT_OK.contains(node.getClass())) {
					optLog("condition node refused: " + node.getClass().getSimpleName());
					ok[0] = false;
					return;
				}
				if (var && !namesOnly) {
					org.eclipse.rdf4j.query.algebra.Var v = (org.eclipse.rdf4j.query.algebra.Var) node;
					if (!v.hasValue()) {
						Integer slot = slots.get(v.getName());
						if (slot == null || (domain & 1L << slot) == 0L) {
							optLog("condition var outside left.possible|right.possible: " + v.getName());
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
		if (plan == null) return "null";
		StringBuilder b = new StringBuilder(plan.getClass().getSimpleName());
		if (plan instanceof FilterPlan f) {
			b.append("[filter=").append(f.filter.getClass().getSimpleName()).append(",mask=")
					.append(f.filterMask < 0 ? "sticky" : Long.toBinaryString(f.filterMask)).append(",termKindFilter=")
					.append(f.termKindFilter != null).append("](").append(describe(f.arg)).append(')');
		} else if (plan instanceof MultiJoinPlan m) {
			b.append("[filters=");
			for (MaskedFilter mf : m.filters) b.append(mf.filter.getClass().getSimpleName()).append("/mask=").append(Long.toBinaryString(mf.mask)).append(";");
			b.append("](");
			for (SlotPlan c : m.children) b.append(describe(c)).append(',');
			b.append(')');
		} else if (plan instanceof PatternPlan p) {
			b.append("[range=").append(p.range).append(",entryDep=").append(p.hasEntryDependentFields()).append(']');
		} else if (plan instanceof ExtensionPlan e) {
			b.append('(').append(describe(e.arg)).append(')');
		} else if (plan instanceof JoinPlan j) {
			b.append('(').append(describe(j.left)).append(',').append(describe(j.right)).append(')');
		} else if (plan instanceof LeftJoinPlan l) {
			b.append("[lexicalCondition=").append(l.lexicalCondition == null ? "null" : l.lexicalCondition.getClass().getSimpleName())
					.append(",lexicalConditionMask=").append(l.lexicalConditionMask < 0 ? "sticky" : Long.toBinaryString(l.lexicalConditionMask))
					.append(",lexicalSharedSlots=").append(java.util.Arrays.toString(l.lexicalSharedSlots))
					.append(",lexicalProblemSlots=").append(java.util.Arrays.toString(l.lexicalProblemSlots))
					.append(",hashKeys=").append(l.lexicalHashKeys).append("](").append(describe(l.left)).append(',').append(describe(l.right)).append(')');
		} else if (plan instanceof UnionPlan u) {
			b.append('(').append(describe(u.left)).append(',').append(describe(u.right)).append(')');
		}
		return b.toString();
	}
'''
rep("	private static String[] namesFor(NativeRowsStep rows) {", helpers+"\n	private static String[] namesFor(NativeRowsStep rows) {")
# log tryCompile entry & plainBody result
rep("		BodyProof proof = plainBody(projection.getArg(), observed);\n",
"		optLog(\"tryCompile argRoot=\" + projection.getArg().getClass().getSimpleName());\n		BodyProof proof = plainBody(projection.getArg(), observed);\n		if (proof == null) optLog(\"plainBody refused (logical)\");\n")
# compiled print
rep("		if (!(compiled instanceof NativeRowsStep rows) || !completeRows(rows, proof, inputs)",
"		optLog(\"compileRowRoot -> \" + (compiled == null ? \"null\" : compiled.getClass().getSimpleName())\n				+ (compiled instanceof NativeRowsStep nr0 ? \" tree=\" + describe(nr0.arg) : \"\"));\n		if (!(compiled instanceof NativeRowsStep rows) || !completeRows(rows, proof, inputs)")
rep("		if (!(rows.source instanceof SyntheticValueSource carrier) || carrier.delegate != source",
"		optLog(\"SEALED\");\n		if (!(rows.source instanceof SyntheticValueSource carrier) || carrier.delegate != source")
# first-check log
rep("""			if (!LmdbNativeExplain.hasOwnLogicalOrigin(node) || node.isIndependentInputScope()
					|| TupleExprs.isVariableScopeChange(node))
				return null;""",
"""			if (!LmdbNativeExplain.hasOwnLogicalOrigin(node) || node.isIndependentInputScope()
					|| TupleExprs.isVariableScopeChange(node)) {
				optLog("plainBody first-check refuses " + node.getClass().getSimpleName() + " ownOrigin="
						+ LmdbNativeExplain.hasOwnLogicalOrigin(node) + " independentInputScope=" + node.isIndependentInputScope()
						+ " variableScopeChange=" + TupleExprs.isVariableScopeChange(node));
				return null;
			}""")
rep("""				if (optional.hasCondition())
					return null;
				left = optional.getLeftArg();""",
"""				if (optional.hasCondition() && !OPT_LET && !OPT_PROBE) {
					optLog("plainBody refuses LeftJoin condition (L273)");
					return null;
				}
				if (optional.hasCondition() && OPT_PROBE && !OPT_LET
						&& !optCondition(optional.getCondition(), slots, 0L, true))
					return null;
				left = optional.getLeftArg();""")
rep("""			} else
				return null;
			if (!visit.after) {""",
"""			} else {
				optLog("plainBody refuses unsupported node class " + type.getSimpleName());
				return null;
			}
			if (!visit.after) {""")
rep("""			long shared = a.possible & b.possible;
			if (type != Union.class &&""",
"""			if (type == LeftJoin.class && OPT_PROBE && !OPT_LET && ((LeftJoin) node).hasCondition()
					&& !optCondition(((LeftJoin) node).getCondition(), slots, a.possible | b.possible, false))
				return null;
			long shared = a.possible & b.possible;
			if (type != Union.class &&""")
# PhysicalProof: FilterPlan under probe
rep("""					} else if (node instanceof LeftJoinPlan optional) {
						pending.push(new PhysicalVisit(optional.right, false));
						pending.push(new PhysicalVisit(optional.left, false));
					} else if (node instanceof UnionPlan union) {
						pending.push(new PhysicalVisit(union.right, false));
						pending.push(new PhysicalVisit(union.left, false));
					} else if (!(node instanceof PatternPlan) && node != EmptyPlan.INSTANCE
							&& node != SingletonPlan.INSTANCE)
						return null;""",
"""					} else if (node instanceof LeftJoinPlan optional) {
						pending.push(new PhysicalVisit(optional.right, false));
						pending.push(new PhysicalVisit(optional.left, false));
					} else if (node instanceof UnionPlan union) {
						pending.push(new PhysicalVisit(union.right, false));
						pending.push(new PhysicalVisit(union.left, false));
					} else if (OPT_PROBE && node instanceof FilterPlan fp) {
						pending.push(new PhysicalVisit(fp.arg, false));
					} else if (!(node instanceof PatternPlan) && node != EmptyPlan.INSTANCE
							&& node != SingletonPlan.INSTANCE) {
						optLog("PhysicalProof refuses node " + node.getClass().getSimpleName());
						return null;
					}""")
rep("""				} else if (node instanceof UnionPlan union) {
					possible = proof.possible.get(union.left) | proof.possible.get(union.right);
				} else {""",
"""				} else if (node instanceof UnionPlan union) {
					possible = proof.possible.get(union.left) | proof.possible.get(union.right);
				} else if (OPT_PROBE && node instanceof FilterPlan fp) {
					possible = proof.possible.get(fp.arg);
				} else {""")
# completeRows reasons
i=s.index("	private static boolean completeRows(")
j=s.index("	private static boolean resourceAuthority(")
seg=s[i:j]
seg=seg.replace("""				|| rows.consumerRequest != null)
			return false;""","""				|| rows.consumerRequest != null)
			return no("rows preconditions (layout/distinct/order/offset/limit/snapshot/inputs/consumer)");""")
seg=seg.replace("""		if (physical == null)
			return false;""","""		if (physical == null)
			return no("PhysicalProof.create null");""")
seg=seg.replace("""				if (pattern.range != null || pattern.hasEntryDependentFields())
					return false;""","""				if (pattern.range != null || pattern.hasEntryDependentFields())
					return no("PatternPlan range=" + pattern.range + " entryDependent=" + pattern.hasEntryDependentFields());""")
seg=seg.replace("""					if (term.bindConstant || term.readOnly || term.preserveExisting)
						return false;""","""					if (term.bindConstant || term.readOnly || term.preserveExisting)
						return no("PatternPlan term flags");""")
seg=seg.replace("""						|| pattern.contexts.isFixed() && pattern.contexts.contains(0L)))
					return false;""","""						|| pattern.contexts.isFixed() && pattern.contexts.contains(0L)))
					return no("PatternPlan context");""")
seg=seg.replace("""if ((possible & 1L << copy.targetSlot) != 0L || (assured & 1L << copy.sourceSlot) == 0L)
						return false;""","""if ((possible & 1L << copy.targetSlot) != 0L || (assured & 1L << copy.sourceSlot) == 0L)
						return no("ExtensionPlan copy");""")
seg=seg.replace("""				if (multi.filters.length != 0)
					return false;""","""				if (multi.filters.length != 0)
					return no("MultiJoinPlan.filters (" + multi.filters.length + ")");""")
seg=seg.replace("""				if (optional.lexicalSharedSlots != null || optional.lexicalCondition != null)
					return false;""","""				if ((optional.lexicalSharedSlots != null || optional.lexicalCondition != null)
						&& !(OPT_PROBE && !OPT_NOLEX))
					return no("LeftJoinPlan lexicalSharedSlots/lexicalCondition (L491; shared="
							+ java.util.Arrays.toString(optional.lexicalSharedSlots) + " cond=" + (optional.lexicalCondition != null) + ")");""")
seg=seg.replace("""						if ((input & 1L << slot) != 0L)
							return false;""","""						if ((input & 1L << slot) != 0L)
							return no("LeftJoinPlan lexicalProblemSlots bound at entry (L495-498) slot=" + slot);""")
seg=seg.replace("""			} else if (node != EmptyPlan.INSTANCE && node != SingletonPlan.INSTANCE)
				return false;""","""			} else if (OPT_PROBE && node instanceof FilterPlan fp) {
				pending.push(new PlanFrame(fp.arg, input));
			} else if (node != EmptyPlan.INSTANCE && node != SingletonPlan.INSTANCE)
				return no("unsupported plan node " + node.getClass().getSimpleName());""")
s=s[:i]+seg+s[j:]
open(P,'w').write(s)
print('ok')
