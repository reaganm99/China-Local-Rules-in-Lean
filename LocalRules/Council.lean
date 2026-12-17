import Std

/-!
房常发〔2023〕45号所附公民旁听办法。来源和适用范围见 data/council.json。
第二条规定申请资格。第五条第二款根据审核通过人数与旁听名额决定是否抽取。
-/
namespace LocalRules.Council

/-- 申请时已经核实的事实。年龄按已满周岁数计算。 -/
structure Applicant where
  age : Nat
  chineseCitizen : Bool
  fullCivilCapacity : Bool
  districtHukou : Bool
  districtResidencePermit : Bool
  libertyRestrictedByLaw : Bool
  politicalRightsDeprived : Bool

def districtConnection (a : Applicant) : Prop :=
  a.districtHukou = true ∨
    (a.districtHukou = false ∧ a.districtResidencePermit = true)

/-- 第二条允许提出申请。审核、名额分配、报名和领证另有程序。 -/
def mayApply (a : Applicant) : Prop :=
  18 ≤ a.age ∧ a.chineseCitizen = true ∧ a.fullCivilCapacity = true ∧
  districtConnection a ∧ a.libertyRestrictedByLaw = false ∧
  a.politicalRightsDeprived = false

theorem districtConnectionIff (a : Applicant) :
    districtConnection a ↔ a.districtHukou = true ∨ a.districtResidencePermit = true := by
  cases h : a.districtHukou <;> simp [districtConnection, h]

theorem exclusionBarsApplication (a : Applicant)
    (h : a.libertyRestrictedByLaw = true ∨ a.politicalRightsDeprived = true) :
    ¬ mayApply a := by
  rintro ⟨_, _, _, _, free, rights⟩
  rcases h with restricted | deprived
  · simp [restricted] at free
  · simp [deprived] at rights

/-- 无本区户籍、已取得本区居住证的中国公民，其他条件满足时以18周岁为界。 -/
theorem permitHolderAgeIff (age : Nat) :
    mayApply ⟨age, true, true, false, true, false, false⟩ ↔ 18 ≤ age := by
  simp [mayApply, districtConnection]

/-- 第五条第二款。人数按办公室审核通过的申请计，名额按本次公告计。 -/
def needsRandomDraw (approved seats : Nat) : Prop := seats < approved

theorem noDrawIff (approved seats : Nat) :
    ¬ needsRandomDraw approved seats ↔ approved ≤ seats := by
  unfold needsRandomDraw
  omega

theorem drawBoundary (seats : Nat) :
    ¬ needsRandomDraw seats seats ∧ needsRandomDraw (seats + 1) seats := by
  unfold needsRandomDraw
  omega

end LocalRules.Council
