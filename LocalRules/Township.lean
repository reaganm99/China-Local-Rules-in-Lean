import Std

/-!
郑湖乡慈善长者食堂实施方案，沙郑政〔2022〕57号，第四部分第（二）项。
按每人每餐的整数元核算。第2点分别写了“年满60周岁及以上长者”
和“年龄60周岁以下的社会用餐需求人群”。这里独立输入两项身份事实，
保留“以下”是否包含本数的两种读法，不推断两类人是否实际重合。
-/
namespace LocalRules.Township

inductive Meal where
  | first
  | second

def price : Meal → Nat
  | .first => 10
  | .second => 8

def seniorShare : Meal → Nat
  | .first => 5
  | .second => 3

/-- 政府补贴含上级补贴，合计为5元。 -/
theorem zhenghuMealBalance (meal : Meal) : seniorShare meal + 5 = price meal := by
  cases meal <;> rfl

def seniorRate (senior : Bool) (age : Nat) : Prop :=
  senior = true ∧ 60 ≤ age

def publicRate (publicDiner includeSixty : Bool) (age : Nat) : Prop :=
  publicDiner = true ∧ (if includeSixty then age ≤ 60 else age < 60)

/-- 若“以下”含本数，两个费率条件同时成立恰需两项身份均成立且恰好60岁。 -/
theorem zhenghuInclusiveOverlap (s p : Bool) (age : Nat) :
    seniorRate s age ∧ publicRate p true age ↔
    s = true ∧ p = true ∧ age = 60 := by
  simp only [seniorRate, publicRate, if_true]
  constructor
  · rintro ⟨⟨hs, hl⟩, hp, hu⟩
    exact ⟨hs, hp, Nat.le_antisymm hu hl⟩
  · rintro ⟨hs, hp, rfl⟩
    exact ⟨⟨hs, Nat.le_refl _⟩, hp, Nat.le_refl _⟩

/-- 若“以下”按未满60岁处理，两项条件不相交。 -/
theorem zhenghuExclusiveDisjoint (s p : Bool) (age : Nat) :
    ¬ (seniorRate s age ∧ publicRate p false age) := by
  simp [seniorRate, publicRate]
  omega

/-- 仅在假设两种身份都成立且年龄条件重合时，两个自费数额才需要进一步择定。 -/
theorem zhenghuPriceDifference (s p : Bool) (age : Nat) (meal : Meal)
    (both : seniorRate s age ∧ publicRate p true age) :
    age = 60 ∧ price meal - seniorShare meal = 5 := by
  refine ⟨((zhenghuInclusiveOverlap s p age).mp both).2.2, ?_⟩
  rw [← zhenghuMealBalance meal]
  omega

end LocalRules.Township
