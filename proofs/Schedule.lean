-- Arithmetic model of check_module. The parser limits the module size to
-- 32-bit declaration indices and the range arithmetic in Blood uses u64.
namespace BLean

def chunks (n : Nat) : Nat :=
  if n = 0 then 0 else 1 + (n - 1) / 256

def Reads (n chunk i : Nat) : Prop :=
  256 * chunk ≤ i ∧ i < min (256 * chunk + 256) n

theorem coverage (n i : Nat) (h : i < n) :
    i / 256 < chunks n ∧ Reads n (i / 256) i := by
  unfold chunks Reads
  split <;> omega

theorem owner (n k i : Nat) (h : Reads n k i) :
    i < n ∧ i / 256 = k := by
  unfold Reads at h
  omega

theorem disjoint (n k l i : Nat) (hk : Reads n k i) (hl : Reads n l i) : k = l := by
  exact (owner n k i hk).2.symm.trans (owner n l i hl).2

theorem bounded (n k : Nat) (hn : n < 2^32) (hk : k < chunks n) :
    k * 256 + 256 < 2^64 := by
  unfold chunks at hk
  split at hk <;> omega

theorem ordered (n k l i j : Nat) (h : k < l) (hi : Reads n k i) (hj : Reads n l j) :
    i < j := by
  unfold Reads at *
  omega

end BLean
