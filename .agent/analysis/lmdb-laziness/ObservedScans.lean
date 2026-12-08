import Sparql12.Patterns

/-!
# The scans a BGP opens are a sound read set

Stated against sparql-lean's `matchBGP` (SPARQL 1.2 Query §18.4).
Check from a built sparql-lean checkout: `lake env lean <path to this file>`.

A store that evaluates a basic graph pattern opens one scan per (pattern, frontier state): the
pattern with the bindings of that state substituted. RDF4J records exactly that bound pattern as
a SERIALIZABLE observation (`getStatements(s, p, o, ctx)` with the join bindings filled in).

`matchBGP_eq_of_agree` says that these observations are enough: if another graph contains the
same triples as far as every scan that the evaluation *actually opened* can see, the evaluation
returns the same solutions. Scans that were never opened (a later pattern behind an empty
frontier) place no requirement on the other graph, so a lazy store owes them neither a snapshot
read nor an observation.
-/

namespace Sparql12.Lazy

open Sparql12

/-- A triple is visible to the scan for `pattern` opened in `state`. -/
def Visible (pattern : TriplePattern) (state : MatchState) (triple : Triple) : Prop :=
  (matchTriple pattern triple state).isSome = true

instance (pattern : TriplePattern) (state : MatchState) : DecidablePred (Visible pattern state) :=
  fun _ => inferInstanceAs (Decidable (_ = true))

/-- `g` and `g'` contain the same triples as far as every scan opened while evaluating
`patterns` on `g` from `state` can see. The scans are those of the run on `g` alone. -/
def Agree (g g' : Graph) : List TriplePattern → MatchState → Prop
  | [], _ => True
  | pattern :: rest, state =>
      (∀ triple, Visible pattern state triple → (triple ∈ g ↔ triple ∈ g')) ∧
        ∀ next ∈ g.val.filterMap (fun triple => matchTriple pattern triple state),
          Agree g g' rest next

/-- A scan returns the same rows on two graphs that agree on the triples it can see. -/
theorem scan_eq_of_agree (g g' : Graph) (pattern : TriplePattern) (state : MatchState)
    (h : ∀ triple, Visible pattern state triple → (triple ∈ g ↔ triple ∈ g')) :
    g.val.filterMap (fun triple => matchTriple pattern triple state) =
      g'.val.filterMap (fun triple => matchTriple pattern triple state) := by
  have narrow : ∀ s : Multiset Triple,
      s.filterMap (fun triple => matchTriple pattern triple state) =
        (s.filter (Visible pattern state)).filterMap
          (fun triple => matchTriple pattern triple state) := by
    intro s
    induction s using Multiset.induction_on with
    | empty => simp
    | cons a s ih =>
      by_cases hv : Visible pattern state a
      · rw [Multiset.filter_cons_of_pos _ hv, Multiset.filterMap_cons, Multiset.filterMap_cons, ih]
      · rw [Multiset.filter_cons_of_neg _ hv, Multiset.filterMap_cons, ih]
        have none : matchTriple pattern a state = none := by
          unfold Visible at hv
          cases hm : matchTriple pattern a state with
          | none => rfl
          | some _ => simp [hm] at hv
        simp [none]
  have visible : g.val.filter (Visible pattern state) = g'.val.filter (Visible pattern state) := by
    have : g.filter (Visible pattern state) = g'.filter (Visible pattern state) := by
      ext triple
      simp only [Finset.mem_filter]
      constructor
      · rintro ⟨hm, hv⟩
        exact ⟨(h triple hv).mp hm, hv⟩
      · rintro ⟨hm, hv⟩
        exact ⟨(h triple hv).mpr hm, hv⟩
    exact congrArg Finset.val this
  rw [narrow g.val, narrow g'.val, visible]

/-- Read-set soundness: agreement on the opened scans gives the same matches. -/
theorem matchBGP_eq_of_agree (g g' : Graph) :
    ∀ (patterns : List TriplePattern) (state : MatchState),
      Agree g g' patterns state → matchBGP patterns g state = matchBGP patterns g' state
  | [], _, _ => rfl
  | pattern :: rest, state, h => by
      obtain ⟨here, later⟩ := h
      unfold matchBGP
      rw [← scan_eq_of_agree g g' pattern state here]
      exact Multiset.bind_congr
        (fun next hnext => matchBGP_eq_of_agree g g' rest next (later next hnext))

/-- The same statement for the solutions of a BGP. -/
theorem evalBGP_eq_of_agree (g g' : Graph) (patterns : List TriplePattern)
    (h : Agree g g' patterns MatchState.empty) : evalBGP g patterns = evalBGP g' patterns := by
  unfold evalBGP
  rw [matchBGP_eq_of_agree g g' patterns MatchState.empty h]

/-- Laziness: when the first scan returns nothing, the remaining patterns are never opened and
the only thing the evaluation has read is that one scan. -/
theorem agree_of_first_scan_empty (g g' : Graph) (pattern : TriplePattern)
    (rest : List TriplePattern) (state : MatchState)
    (here : ∀ triple, Visible pattern state triple → (triple ∈ g ↔ triple ∈ g'))
    (empty : g.val.filterMap (fun triple => matchTriple pattern triple state) = 0) :
    Agree g g' (pattern :: rest) state := by
  refine ⟨here, ?_⟩
  intro next hnext
  rw [empty] at hnext
  exact absurd hnext (Multiset.notMem_zero next)

end Sparql12.Lazy
