/-!
# What a snapshot transaction may leave undone

A small model of the RDF4J Sail transaction layer, in core Lean (no imports), used to check which
eager steps of an LMDB SNAPSHOT / SERIALIZABLE transaction can be deferred or dropped.
Check with `lean TxnLaziness.lean`.

* A store state is a value of `S`; a committed transaction is a function `S → S`.
* A transaction reads a result from the state it sees and chooses its write from that result.
* Under snapshot isolation it reads the snapshot state and its write lands on the current state.
* SERIALIZABLE adds validation: the reads must give the same result on the current state.
  `ObservedScans.lean` shows that agreement on the observed scans implies exactly that.

Results
* `readOnly_serializable`      a read-only transaction is serializable with no validation at all
* `publish_identity`           and publishing it changes nothing, so the publication can be skipped
* `validated_serializable`     a writing transaction is serializable once its reads are validated
* `unvalidated_writer_not_serial`  validation cannot be dropped for writers (lost update)
* `conflict_append`, `conflict_congr`  validation depends only on the set of observations, not on
                               when, in what order or in how many pieces they were recorded
* `view_skip_empty`            a generation holding only observations is invisible to readers
-/

namespace TxnLazy

/-- A committed write. -/
abbrev Write (S : Type) := S → S

/-- The store after a list of commits. -/
def run {S : Type} (init : S) (ws : List (Write S)) : S := ws.foldl (fun s w => w s) init

theorem run_append {S : Type} (init : S) (a b : List (Write S)) :
    run init (a ++ b) = run (run init a) b := by
  simp [run, List.foldl_append]

/-- A transaction: what it reads, and the write it derives from what it read. -/
structure Txn (S R : Type) where
  read : S → R
  effect : R → Write S

namespace Txn
variable {S R : Type}

/-- Run alone on `s`: the result it sees and the state it leaves. -/
def serial (t : Txn S R) (s : S) : R × S := (t.read s, t.effect (t.read s) s)

/-- Snapshot execution: read `snap`, apply the write to `cur`. No validation. -/
def snapshot (t : Txn S R) (snap cur : S) : R × S := (t.read snap, t.effect (t.read snap) cur)

/-- The transaction never changes the store. -/
def ReadOnly (t : Txn S R) : Prop := ∀ r, t.effect r = id

end Txn

variable {S R : Type}

/-- A read-only transaction whose snapshot follows `pre` and that commits after `mid`, with no
validation, sees and leaves exactly what the serial schedule `pre; t; mid` sees and leaves. -/
theorem readOnly_serializable (t : Txn S R) (ro : t.ReadOnly) (init : S) (pre mid : List (Write S)) :
    t.snapshot (run init pre) (run init (pre ++ mid)) =
      ((t.serial (run init pre)).1, run (t.serial (run init pre)).2 mid) := by
  simp [Txn.snapshot, Txn.serial, ro (t.read (run init pre)), run_append]

/-- Publishing a read-only transaction is the identity on every later state. -/
theorem publish_identity (init : S) (pre post : List (Write S)) :
    run init (pre ++ [id] ++ post) = run init (pre ++ post) := by
  simp [run, List.foldl_append]

/-- A transaction whose reads give the same result on the current state as on its snapshot
behaves as if it ran alone at its commit position. -/
theorem validated_serializable (t : Txn S R) (snap cur : S) (valid : t.read cur = t.read snap) :
    t.snapshot snap cur = t.serial cur := by
  simp [Txn.snapshot, Txn.serial, valid]

/-- The increment of the GitHub issue: read a counter, write the value read plus one. -/
def increment : Txn Nat Nat := ⟨id, fun r _ => r + 1⟩

/-- Without validation a writer is not serializable. Two increments read the snapshot `0`; the
first commits, the second then writes onto the first's result and leaves 1. Run one after the
other they leave 2. -/
theorem unvalidated_writer_not_serial :
    (increment.snapshot 0 (increment.serial 0).2).2 = 1 ∧
      (increment.serial (increment.serial 0).2).2 = 2 := by
  decide

/-! ## Recording observations lazily -/

section Observations
variable {O W : Type} (touches : W → O → Prop)

/-- Validation fails when a write committed since the snapshot touches an observation. -/
def Conflict (obs : List O) (hist : List W) : Prop := ∃ o ∈ obs, ∃ w ∈ hist, touches w o

/-- One buffer per transaction or one changeset per read: the verdict is the same. -/
theorem conflict_append (a b : List O) (hist : List W) :
    Conflict touches (a ++ b) hist ↔ Conflict touches a hist ∨ Conflict touches b hist := by
  constructor
  · rintro ⟨o, ho, rest⟩
    rcases List.mem_append.mp ho with h | h
    · exact Or.inl ⟨o, h, rest⟩
    · exact Or.inr ⟨o, h, rest⟩
  · rintro (⟨o, ho, rest⟩ | ⟨o, ho, rest⟩)
    · exact ⟨o, List.mem_append.mpr (Or.inl ho), rest⟩
    · exact ⟨o, List.mem_append.mpr (Or.inr ho), rest⟩

/-- Order, duplication and time of recording do not matter, only the set present at validation. -/
theorem conflict_congr (a b : List O) (hist : List W) (same : ∀ o, o ∈ a ↔ o ∈ b) :
    Conflict touches a hist ↔ Conflict touches b hist := by
  constructor
  · rintro ⟨o, ho, rest⟩
    exact ⟨o, (same o).mp ho, rest⟩
  · rintro ⟨o, ho, rest⟩
    exact ⟨o, (same o).mpr ho, rest⟩

/-- No history to validate against, no conflict: a transaction that cannot have been overtaken
needs no observations at all. -/
theorem no_conflict_without_history (obs : List O) : ¬ Conflict touches obs [] := by
  rintro ⟨_, _, _, hw, _⟩
  cases hw

end Observations

/-! ## Reading through generations -/

section Generations
variable {T : Type}

/-- One buffered generation of a transaction branch. -/
structure Gen (T : Type) where
  added : T → Prop
  removed : T → Prop

/-- A generation with no statement changes, such as one that only carries observations. -/
def Gen.Empty (g : Gen T) : Prop := (∀ t, ¬ g.added t) ∧ ∀ t, ¬ g.removed t

/-- What a reader sees through one generation. -/
def overlay (g : Gen T) (base : T → Prop) : T → Prop := fun t => (base t ∧ ¬ g.removed t) ∨ g.added t

/-- What a reader sees through all generations, oldest first. -/
def view (base : T → Prop) (gens : List (Gen T)) : T → Prop := gens.foldl (fun b g => overlay g b) base

theorem overlay_empty (g : Gen T) (empty : g.Empty) (base : T → Prop) : overlay g base = base := by
  funext t
  apply propext
  constructor
  · rintro (⟨h, _⟩ | h)
    · exact h
    · exact absurd h (empty.1 t)
  · intro h
    exact Or.inl ⟨h, empty.2 t⟩

/-- A reader may skip any generation that has no statement changes. -/
theorem view_skip_empty (base : T → Prop) (older newer : List (Gen T)) (g : Gen T) (empty : g.Empty) :
    view base (older ++ [g] ++ newer) = view base (older ++ newer) := by
  simp [view, List.foldl_append, overlay_empty g empty]

end Generations

end TxnLazy
