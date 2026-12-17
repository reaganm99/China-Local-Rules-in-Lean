import Std

/-!
叶府规〔2024〕2号。只计算已具资格人员的年缴费及给定初算额的年度封顶。
金额单位为分。输入的初算额不再核算医疗票据、比例、起付线和其他救助。
-/
namespace LocalRules.Yexie

/-- 满足个人缴费减免条件的两项外部事实。 -/
structure Enrollment where
  enrolledInWindow : Bool
  civilAssistanceReduction : Bool

def annualFee (p : Enrollment) : Nat :=
  if p.enrolledInWindow && p.civilAssistanceReduction then 0 else 5000

theorem waiverIff (p : Enrollment) :
    annualFee p = 0 ↔ p.enrolledInWindow = true ∧ p.civilAssistanceReduction = true := by
  simp [annualFee]

theorem feeWithoutReduction (p : Enrollment)
    (h : p.civilAssistanceReduction = false) : annualFee p = 5000 := by
  simp [annualFee, h]

def annualCap : Nat := 10000000

/-- 同一人同一年度，已付累计与新增初算金额均为非负整数，单位为分。 -/
def additionalPayment (paid proposed : Nat) : Nat :=
  min proposed (annualCap - paid)

theorem capRespected (paid proposed : Nat) (h : paid ≤ annualCap) :
    paid + additionalPayment paid proposed ≤ annualCap := by
  unfold additionalPayment
  omega

theorem noFurtherPayment (paid proposed : Nat) (h : annualCap ≤ paid) :
    additionalPayment paid proposed = 0 := by
  unfold additionalPayment
  omega

theorem splitPayment (paid a b : Nat) :
    additionalPayment paid a + additionalPayment (paid + additionalPayment paid a) b =
      additionalPayment paid (a+b) := by
  unfold additionalPayment
  omega

end LocalRules.Yexie
