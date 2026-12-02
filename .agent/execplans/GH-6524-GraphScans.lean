import Sparql12.GraphBindingFacts
import Sparql12.RewriteGroups

namespace GraphScans
open Sparql12

-- Restriction changes only the set of named graphs offered to the original GRAPH.
def selected (left : Mapping) (v : Var) (names : Finset Term) : Finset Term :=
  match Mapping.lookup left v with
  | none => names
  | some wanted => names.filter (fun name => name = wanted)

theorem optionalGraph (left : Bag) (accept : Mapping → Bool) (v : Var)
    (body : Term → Bag) (names : Finset Term) :
    Bag.leftJoin accept left (Bag.graph v body names) =
      left.bind (fun row =>
        let hits := Bag.filter accept (Bag.joinRow row (Bag.graph v body (selected row v names)))
        if hits = 0 then {row} else hits) := by
  unfold Bag.leftJoin
  apply congrArg (fun f : Mapping → Bag => left.bind f)
  funext row
  cases h : Mapping.lookup row v with
  | none => simp [selected, h]
  | some wanted =>
    simp only [selected, h]
    rw [Bag.graph_prune_bound row v wanted body names h]

private def witnesses (left : Mapping) (right : Bag) : Bag :=
  Bag.filter (fun row => Mapping.compatible left row && Mapping.sharedDomain left row) right

private theorem witnessPrune (left : Mapping) (v : Var) (wanted : Term) (body : Term → Bag)
    (names : Finset Term) (bound : Mapping.lookup left v = some wanted) :
    witnesses left (Bag.graph v body names) =
      witnesses left (Bag.graph v body (names.filter (fun name => name = wanted))) := by
  simp only [witnesses, Bag.filter, Bag.graph, Finset.filter_val, Multiset.filter_bind, Multiset.bind_filter]
  apply congrArg (fun f : Term → Bag => names.val.bind f)
  funext name
  by_cases same : name = wanted
  · simp [same]
  · simp only [ite_eq_right same, Multiset.filter_zero]
    apply Multiset.filter_eq_nil.mpr
    intro rhs hr accepts
    have compat : Mapping.Compatible left rhs := by
      simpa [Mapping.compatible] using (Bool.and_eq_true_iff.mp accepts).1
    exact same (Mapping.compatible_agree compat bound (Bag.boundTo_attachGraph v name (body name) rhs hr)).symm

theorem minusGraph (left : Bag) (v : Var) (body : Term → Bag) (names : Finset Term) :
    Bag.minus left (Bag.graph v body names) =
      Bag.filter (fun row => decide (witnesses row (Bag.graph v body (selected row v names)) = 0)) left := by
  unfold Bag.minus
  apply congrArg (fun f : Mapping → Bool => Bag.filter f left)
  funext row
  change decide (witnesses row _ = 0) = _
  cases h : Mapping.lookup row v with
  | none => simp [selected, h]
  | some wanted =>
    simp only [selected, h]
    rw [witnessPrune row v wanted body names h]

theorem groupedSum (items : List (GroupKey × Solution)) (wanted : GroupKey)
    (sem : ScalarSemantics) (ctx : ExprContext) (arg : Solution → Result) :
    evalAggregateValues sem ctx .sum "" (((groupRows items).lookup wanted).getD [] |>.map arg) =
      evalAggregateValues sem ctx .sum "" ((items.filter (fun e => decide (e.1 = wanted))).map (fun e => arg e.2)) := by
  rw [Sparql12.Rewrites.group_bucket_exact]
  simp [List.map_map, Function.comp_def]

-- Preserve the group list as well: no output group is synthesized for a missing key.
theorem selectedGroupedSums (items : List (GroupKey × Solution)) (keep : GroupKey → Bool)
    (sem : ScalarSemantics) (ctx : ExprContext) (arg : Solution → Result) :
    ((groupRows items).filter (fun group => keep group.1)).map
      (fun group => (group.1, evalAggregateValues sem ctx .sum "" (group.2.map arg))) =
    (groupRows (items.filter (fun item => keep item.1))).map
      (fun group => (group.1, evalAggregateValues sem ctx .sum "" (group.2.map arg))) := by
  rw [Sparql12.Rewrites.having_group_key]

-- RDF4J's ordinary UNION consumes the left arm, then the right arm.
theorem orderedUnionSelection {α : Type} (keep : α → Bool) (left right : List α) :
    (left ++ right).filter keep = left.filter keep ++ right.filter keep := by rw [List.filter_append]

-- A bag equality alone cannot justify driving the outer join in a different order below LIMIT.
theorem limitObservesOrder :
    ([0, 1] : List Nat).Perm [1, 0] ∧ ([0, 1] : List Nat).take 1 ≠ [1, 0].take 1 := by
  exact ⟨List.Perm.swap .., by decide⟩

#print axioms limitObservesOrder
#print axioms orderedUnionSelection
#print axioms selectedGroupedSums
#print axioms optionalGraph
#print axioms minusGraph
#print axioms groupedSum
end GraphScans
