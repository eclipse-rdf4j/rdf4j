import re
C='/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-5bPeTt/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad/trees/triage-a3-q0/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/'
O='/private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/triage-families/a3/orderby-bind-facts/'
mapping=[]
# ---------- NativeSealedProjection
s=open(C+'NativeSealedProjection.java').read()
def rep(old,new,cnt=1):
    global s
    assert s.count(old)==cnt,(s.count(old),old[:80]); s=s.replace(old,new)
# logical lift in plainBody Extension
rep("""					if (element.getClass() != ExtensionElem.class || !TupleExprs.isEvaluatedExtensionElement(element)
							|| element.getExpr().getClass() != Var.class)
						return null;
					Var variable = (Var) element.getExpr();""","""					if (OB_LIFT >= 1 && element.getClass() == ExtensionElem.class
							&& element.getExpr().getClass() != Var.class && element.getName() != null) {
						Integer computedTarget = slots.get(element.getName());
						if (computedTarget == null) {
							computedTarget = slots.size();
							slots.put(element.getName(), computedTarget);
						}
						possible |= 1L << computedTarget; // computed: possible, never assured
						targets.add(element.getName());
						liftedComputed = true;
						continue;
					}
					if (element.getClass() != ExtensionElem.class || !TupleExprs.isEvaluatedExtensionElement(element)
							|| element.getExpr().getClass() != Var.class)
						return null;
					Var variable = (Var) element.getExpr();""")
rep("				java.util.ArrayList<Alias> copies = new java.util.ArrayList<>();\n				for (ExtensionElem element : extension.getElements()) {","				java.util.ArrayList<Alias> copies = new java.util.ArrayList<>();\n				boolean liftedComputed = false;\n				for (ExtensionElem element : extension.getElements()) {")
rep("				if (copies.isEmpty())\n					return null;\n				recipes.merge(List.copyOf(copies), 1, Integer::sum);\n				domains.put(node, new Domain(possible, assured, resources));","				if (copies.isEmpty() && !liftedComputed)\n					return null;\n				if (!copies.isEmpty())\n					recipes.merge(List.copyOf(copies), 1, Integer::sum);\n				domains.put(node, new Domain(possible, assured, resources));")
# physical lift
rep("""					for (CopyBinding copy : extension.copies) {
						if (copy.sourceSlot < 0 ||""","""					boolean liftedPhysical = false;
					for (CopyBinding copy : extension.copies) {
						if (OB_LIFT >= 2 && copy.computed != null && copy.targetSlot >= 0
								&& copy.targetSlot < layout.slotNames().length) {
							possible |= 1L << copy.targetSlot;
							liftedPhysical = true;
							continue;
						}
						if (copy.sourceSlot < 0 ||""")
rep("					if (copies.isEmpty())\n						return null;\n					recipes.merge(List.copyOf(copies), 1, Integer::sum);\n					proof.assured.put(node, assured);","					if (copies.isEmpty() && !liftedPhysical)\n						return null;\n					if (!copies.isEmpty())\n						recipes.merge(List.copyOf(copies), 1, Integer::sum);\n					proof.assured.put(node, assured);")
rep("""				for (CopyBinding copy : extension.copies) {
					if ((possible & 1L << copy.targetSlot) != 0L || (assured & 1L << copy.sourceSlot) == 0L)
						return false;""","""				for (CopyBinding copy : extension.copies) {
					if (OB_LIFT >= 2 && copy.computed != null) {
						possible |= 1L << copy.targetSlot;
						continue;
					}
					if ((possible & 1L << copy.targetSlot) != 0L || (assured & 1L << copy.sourceSlot) == 0L)
						return false;""")
# numbering
def number(seg,kind,pat,repl):
    out=[];n=[0];lines=seg.split('\n')
    for i,l in enumerate(lines):
        if pat in l:
            n[0]+=1; mapping.append((kind,n[0],(lines[i-1].strip()+' || '+l.strip())[:170])); l=l.replace(pat,repl%(kind,n[0]))
        out.append(l)
    return '\n'.join(out)
a=s.index("	static QueryEvaluationStep tryCompile("); b=s.index("	private static String[] namesFor(")
s=s[:a]+number(s[a:b],'T','return semantic;','return optSem("%s%d", semantic);')+s[b:]
a=s.index("	private static BodyProof plainBody("); b=s.index("	private record Alias(")
s=s[:a]+number(s[a:b],'L','return null;','return optNull("%s%d");')+s[b:]
a=s.index("		static PhysicalProof create("); b=s.index("	private record PlanFrame(")
s=s[:a]+number(s[a:b],'P','return null;','return optNull("%s%d");')+s[b:]
a=s.index("	private static boolean completeRows("); b=s.index("	private static boolean resourceAuthority(")
s=s[:a]+number(s[a:b],'R','return false;','return optNo("%s%d");')+s[b:]
helper='''	static final int OB_LIFT = Integer.getInteger("triage.obLift", 0);
	static final boolean OB_LOG = Boolean.getBoolean("triage.obLog");

	private static QueryEvaluationStep optSem(String site, QueryEvaluationStep semantic) {
		if (OB_LOG) System.err.println("TRIAGE-OB refuse " + site);
		return semantic;
	}

	private static <T> T optNull(String site) {
		if (OB_LOG) System.err.println("TRIAGE-OB refuse " + site);
		return null;
	}

	private static boolean optNo(String site) {
		if (OB_LOG) System.err.println("TRIAGE-OB refuse " + site);
		return false;
	}

	static String describe(SlotPlan plan) {
		if (plan == null) return "null";
		StringBuilder b = new StringBuilder(plan.getClass().getSimpleName());
		if (plan instanceof FilterPlan f) {
			b.append('(').append(describe(f.arg)).append(')');
		} else if (plan instanceof MultiJoinPlan m) {
			b.append("[filters=").append(m.filters.length).append("](");
			for (SlotPlan c : m.children) b.append(describe(c)).append(',');
			b.append(')');
		} else if (plan instanceof PatternPlan p) {
			b.append("[range=").append(p.range != null).append(']');
		} else if (plan instanceof ExtensionPlan e) {
			b.append("[copies=");
			for (CopyBinding c : e.copies) b.append("{src=").append(c.sourceSlot).append(",tgt=").append(c.targetSlot).append(",assignment=").append(c.assignment).append(",computed=").append(c.computed != null).append(",computedValue=").append(c.computedValue != null).append(",nullOnErr=").append(c.setNullOnError).append(",termChecked=").append(c.termChecked).append(",const=").append(c.constant != NativeLmdbQuerySource.UNKNOWN_ID).append('}');
			b.append("](").append(describe(e.arg)).append(')');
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
rep("	private static String[] namesFor(NativeRowsStep rows) {",helper+"	private static String[] namesFor(NativeRowsStep rows) {")
rep("		if (!(compiled instanceof NativeRowsStep rows) || !completeRows(rows, proof, inputs)","		if (OB_LOG) System.err.println(\"TRIAGE-OB compileRowRoot -> \" + (compiled == null ? \"null\" : compiled.getClass().getSimpleName()) + (compiled instanceof NativeRowsStep nr0 ? \" tree=\" + describe(nr0.arg) + \" orderSlots=\" + nr0.orderSlots.length + \" limit=\" + nr0.limit + \" offset=\" + nr0.offset + \" distinct=\" + nr0.distinct : \"\"));\n		if (!(compiled instanceof NativeRowsStep rows) || !completeRows(rows, proof, inputs)")
rep("		if (!(rows.source instanceof SyntheticValueSource carrier) || carrier.delegate != source","		if (OB_LOG) System.err.println(\"TRIAGE-OB SEALED\");\n		if (!(rows.source instanceof SyntheticValueSource carrier) || carrier.delegate != source")
rep("		BodyProof proof = plainBody(projection.getArg(), observed);","		if (OB_LOG) System.err.println(\"TRIAGE-OB tryCompile entered; expression=\" + expression.getClass().getSimpleName() + \" bodyRoot=\" + projection.getArg().getClass().getSimpleName());\n		BodyProof proof = plainBody(projection.getArg(), observed);")
open(C+'NativeSealedProjection.java','w').write(s)
# ---------- NativeRootPipeline
p=open(C+'NativeRootPipeline.java').read()
def rp(old,new):
    global p
    assert p.count(old)==1,(p.count(old),old[:80]); p=p.replace(old,new)
rp("""			LmdbNativeEvaluationStrategy strategy, NativeLmdbQuerySource source) {
		// Aggregate roots already use""","""			LmdbNativeEvaluationStrategy strategy, NativeLmdbQuerySource source) {
		if (Boolean.getBoolean("triage.boundaryOff")) {
			return null;
		}
		// Aggregate roots already use""")
rp("""		if (!(node instanceof org.eclipse.rdf4j.query.algebra.Projection projection)
				|| !needsSemanticProjection(projection)""","""		if (Boolean.getBoolean("triage.obLog")) {
			System.err.println("TRIAGE-OB boundary candidate; wrappers=" + wrappers.stream().map(w -> w.getClass().getSimpleName()).toList()
					+ " node=" + node.getClass().getSimpleName() + " enabledModifiers=" + enabled());
			System.err.println("TRIAGE-OB algebra:\\n" + expression);
		}
		if (!(node instanceof org.eclipse.rdf4j.query.algebra.Projection projection)
				|| !needsSemanticProjection(projection)""")
# exits in needsSemanticProjection
rp("""		if (projection.getProjectionContext() != null || projection.getInheritedGraphParameter() != null) {
			return true;
		}""","""		if (projection.getProjectionContext() != null || projection.getInheritedGraphParameter() != null) {
			exitLog("E1");
			return true;
		}""")
rp("""		if (!facts.guaranteedOutputsKnown() || producer == null && authority == null) {
			return true;
		}""","""		if (!facts.guaranteedOutputsKnown() || producer == null && authority == null) {
			exitLog(!facts.guaranteedOutputsKnown() ? "E2a (guaranteed outputs unknown)" : "E2b (no NativeBGPOrigin and no authority proof; arg root=" + projection.getArg().getClass().getSimpleName() + ")");
			return true;
		}""")
rp("""			if (!targets.add(element.getProjectionAlias().orElse(element.getName()))
					|| !facts.guaranteedOutputs().contains(element.getName())
					|| !guaranteed.contains(element.getName())) {
				return true;""","""			if (!targets.add(element.getProjectionAlias().orElse(element.getName()))
					|| !facts.guaranteedOutputs().contains(element.getName())
					|| !guaranteed.contains(element.getName())) {
				exitLog(!facts.guaranteedOutputs().contains(element.getName()) ? "E3b (" + element.getName() + " not in binding facts)" : !guaranteed.contains(element.getName()) ? "E3c (" + element.getName() + " not guaranteed by origin/authority)" : "E3a (duplicate target)");
				return true;""")
rp("	private static boolean needsSemanticProjection(","	private static void exitLog(String exit) {\n		if (Boolean.getBoolean(\"triage.obLog\")) System.err.println(\"TRIAGE-OB boundary exit \" + exit);\n	}\n\n	private static boolean needsSemanticProjection(")
open(C+'NativeRootPipeline.java','w').write(p)
open(O+'ob_mapping.txt','w').write('\n'.join('%s%d\t%s'%m for m in mapping))
print('applied',len(mapping))
