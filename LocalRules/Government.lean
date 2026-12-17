import Std

/-!
江苏省与苏州市政府文件的条款模型。原文和适用限制见 data/government.json。
时间参数采用已按相应期间规则核定的日数。金额参数均为人民币分。
-/
namespace LocalRules.Government

/- 江苏省人民政府令第158号《江苏省行政规范性文件管理规定》第十七条第二款。
   限乡镇人民政府或街道办事处制定的行政规范性文件。这里只判断审核分工。 -/
inductive ReviewRoute where
  | inHouse
  | designatedByCounty
  deriving DecidableEq, Repr

/-- 输入分别表示是否已明确专门审核机构、是否已明确专门审核人员。 -/
def reviewRoute (hasOffice hasOfficer : Bool) : ReviewRoute :=
  if hasOffice || hasOfficer then .inHouse else .designatedByCounty

theorem inHouseReviewIff (office officer : Bool) :
    reviewRoute office officer = .inHouse ↔ office = true ∨ officer = true := by
  cases office <;> cases officer <;> decide

theorem countyReviewIff (office officer : Bool) :
    reviewRoute office officer = .designatedByCounty ↔ office = false ∧ officer = false := by
  cases office <;> cases officer <;> decide

/- 苏州市人民政府令第161号《苏州市人民政府规章制定规定》第五十条第一款。
   公布后的市政府网站解读义务独立于其他宣传途径。none 表示期限内外均未刊发。 -/
structure RuleOutreach where
  websiteDay : Option Nat
  otherChannelsUsed : Bool

def websiteDutyMet (record : RuleOutreach) : Prop :=
  ∃ d, record.websiteDay = some d ∧ d ≤ 30

theorem websiteDeadlineIff (d : Nat) (other : Bool) :
    websiteDutyMet ⟨some d, other⟩ ↔ d ≤ 30 := by
  simp [websiteDutyMet]

theorem otherChannelsInsufficient (other : Bool) :
    ¬ websiteDutyMet ⟨none, other⟩ := by
  simp [websiteDutyMet]

theorem websiteBoundary :
    websiteDutyMet ⟨some 30, false⟩ ∧ ¬ websiteDutyMet ⟨some 31, true⟩ := by
  simp [websiteDeadlineIff]

/- 苏政规〔2025〕4号《江苏省公共信用信息管理办法》第三十四条第二款。
   自收到书面异议申请后计算，单独检查核实处理期限。 -/
def objectionHandledInTime (workdays : Nat) : Prop := workdays ≤ 7

theorem objectionOverdueIff (d : Nat) :
    ¬ objectionHandledInTime d ↔ 8 ≤ d := by
  unfold objectionHandledInTime
  omega

theorem objectionBoundary :
    objectionHandledInTime 7 ∧ ¬ objectionHandledInTime 8 := by
  unfold objectionHandledInTime
  decide

/- 苏府规字〔2025〕19号“成林计划”扶持措施第7项，限苏州市独角兽培育企业。
   yearPaid 与 totalPaid 为本次支持前的本年及累计已支持金额，后者已经包含前者。
   以分计，每年最高200万元，累计最高1000万元。 -/
def withinSupportCaps (yearPaid totalPaid proposed : Nat) : Prop :=
  yearPaid + proposed ≤ 200000000 ∧ totalPaid + proposed ≤ 1000000000

def remainingSupport (yearPaid totalPaid : Nat) : Nat :=
  min (200000000 - yearPaid) (1000000000 - totalPaid)

/-- 当历史金额未超上限时，拟增加金额必须同时受两项剩余额度约束。 -/
theorem supportRemainingIff (yearPaid totalPaid proposed : Nat)
    (hy : yearPaid ≤ 200000000) (ht : totalPaid ≤ 1000000000) :
    withinSupportCaps yearPaid totalPaid proposed ↔
      proposed ≤ remainingSupport yearPaid totalPaid := by
  unfold withinSupportCaps remainingSupport
  omega

/-- 两个上限都可以恰好达到。另两例分别只超出年限额一分、只超出累计限额一分。 -/
theorem supportBoundary :
    withinSupportCaps 0 800000000 200000000 ∧
    ¬ withinSupportCaps 0 0 200000001 ∧
    ¬ withinSupportCaps 0 800000001 200000000 := by
  unfold withinSupportCaps
  decide

end LocalRules.Government
