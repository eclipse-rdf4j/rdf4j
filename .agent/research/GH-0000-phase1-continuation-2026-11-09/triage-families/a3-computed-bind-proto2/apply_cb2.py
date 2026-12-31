P='/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-5bPeTt/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad/trees/triage-a3-q0/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/NativeSealedProjection.java'
s=open(P).read()
def rep(old,new):
    global s
    assert s.count(old)==1,(s.count(old),old[:90]); s=s.replace(old,new)
rep("		Map<List<String>, Integer> computedRecipes = new HashMap<>();\n		IdentityHashMap<TupleExpr, Boolean> spine = mandatorySpine(body);","		Map<List<String>, Integer> computedRecipes = new HashMap<>();\n		// Slots that are computed targets inside each node's subtree, carried beside Domain so no Domain consumer\n		// changes. A computed value's id is not a store id, so such a name never serves as a join key or condition name.\n		IdentityHashMap<TupleExpr, Long> computedMasks = new IdentityHashMap<>();\n		IdentityHashMap<TupleExpr, Boolean> spine = mandatorySpine(body);")
rep("				java.util.ArrayList<String> computedTargets = new java.util.ArrayList<>();\n				for (ExtensionElem element : extension.getElements()) {","				java.util.ArrayList<String> computedTargets = new java.util.ArrayList<>();\n				long computedMask = computedMasks.getOrDefault(extension.getArg(), 0L);\n				for (ExtensionElem element : extension.getElements()) {")
rep("						possible |= computedBit;\n						computedTargets.add(element.getName());","						possible |= computedBit;\n						computedMask |= computedBit;\n						computedTargets.add(element.getName());")
rep("				if (!computedTargets.isEmpty())\n					computedRecipes.merge(List.copyOf(computedTargets), 1, Integer::sum);\n				domains.put(node, new Domain(possible, assured, resources));","				if (!computedTargets.isEmpty())\n					computedRecipes.merge(List.copyOf(computedTargets), 1, Integer::sum);\n				computedMasks.put(node, computedMask);\n				domains.put(node, new Domain(possible, assured, resources));")
rep("			Domain a = domains.get(left), b = domains.get(right);\n			Set<String> conditionNames = conditionVars.get(node);","""			Domain a = domains.get(left), b = domains.get(right);
			long computedBoth = computedMasks.getOrDefault(left, 0L) | computedMasks.getOrDefault(right, 0L);
			computedMasks.put(node, computedBoth);
			if (type != Union.class && (a.possible & b.possible & computedBoth) != 0L)
				return null; // A computed target is never a Join/LeftJoin key.
			Set<String> conditionNames = conditionVars.get(node);""")
rep("					Integer slot = slots.get(name);\n					if (slot == null || (produced & 1L << slot) == 0L)\n						return null;\n				}\n				conditions++;","					Integer slot = slots.get(name);\n					if (slot == null || (produced & 1L << slot) == 0L || (computedBoth & 1L << slot) != 0L)\n						return null; // nor a computed target a condition name\n				}\n				conditions++;")
open(P,'w').write(s); print('rule ok')
