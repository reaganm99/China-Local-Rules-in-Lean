import Std

/-!
乡、镇、街道各选一条可复核的规则。文号、效力线索和原文见 data/grassroots.json。
日期、金额和资格事实的核定由外部完成。以下函数只计算所列条件的后果。
-/
namespace LocalRules.Grassroots

/-! ### 临塘乡（临府字〔2025〕6号，第一部分第（一）项第2目）

只检验重度残疾人护理补贴的正面条件。months 是因残疾产生的指定支出
持续的完整月数。等级按证件上的整数输入。其他补贴的排除与衔接另行核对。
-/
def lintangCareTest (localHukou secondGenCard : Bool) (grade months : Nat) : Bool :=
  localHukou && secondGenCard && (grade == 1 || grade == 2) && decide (6 ≤ months)

theorem lintangCareTest_iff (h c : Bool) (grade months : Nat) :
    lintangCareTest h c grade months = true ↔
      h = true ∧ c = true ∧ (grade = 1 ∨ grade = 2) ∧ 6 ≤ months := by
  simp [lintangCareTest, and_assoc]

theorem lintangCare_boundary :
    lintangCareTest true true 2 5 = false ∧
    lintangCareTest true true 2 6 = true ∧
    lintangCareTest true true 3 6 = false := by
  decide

theorem lintangCare_duration_mono (h c : Bool) (grade first later : Nat)
    (passed : lintangCareTest h c grade first = true) (le : first ≤ later) :
    lintangCareTest h c grade later = true := by
  obtain ⟨hh, hc, hg, hm⟩ := (lintangCareTest_iff ..).mp passed
  exact (lintangCareTest_iff ..).mpr ⟨hh, hc, hg, Nat.le_trans hm le⟩

/-! ### 北蔡镇（浦北府规〔2024〕1号，第六部分第（二）项）

对参加受理中心组织的招聘会的企业，按单场实际符合条件的人数，
汇总交通误餐费补贴标准，单位为元。
-/
def beicaiFairYuan (people : Nat) : Nat := 200 * min people 3

theorem beicaiFair_cap (people : Nat) : beicaiFairYuan people ≤ 600 := by
  unfold beicaiFairYuan
  omega

theorem beicaiFair_full_iff (people : Nat) : beicaiFairYuan people = 600 ↔ 3 ≤ people := by
  unfold beicaiFairYuan
  omega

theorem beicaiFair_boundary :
    beicaiFairYuan 2 = 400 ∧ beicaiFairYuan 3 = 600 ∧ beicaiFairYuan 4 = 600 := by
  decide

/-! ### 老西门街道（黄老办规〔2024〕1号，第四项）

eligibleEmployer 表示本市用人单位，已排除机关事业单位、劳务派遣公司。
hires 是该年度新招用的本街道人员中，合同期限、登记备案、社保缴纳和
稳定就业满三个月均已核实的人数。只算该项一次性带动就业补贴的标准。
-/
def laoximenHiringYuan (eligibleEmployer : Bool) (hires : Nat) : Nat :=
  if eligibleEmployer = true ∧ 5 ≤ hires then 10000 else 0

theorem laoximenHiring_iff (eligibleEmployer : Bool) (hires : Nat) :
    laoximenHiringYuan eligibleEmployer hires = 10000 ↔
      eligibleEmployer = true ∧ 5 ≤ hires := by
  simp [laoximenHiringYuan]

theorem laoximenHiring_once (hires : Nat) (h : 5 ≤ hires) :
    laoximenHiringYuan true hires = laoximenHiringYuan true 5 := by
  simp [laoximenHiringYuan, h]

theorem laoximenHiring_boundary :
    laoximenHiringYuan true 4 = 0 ∧ laoximenHiringYuan true 5 = 10000 ∧
    laoximenHiringYuan true 10 = 10000 ∧ laoximenHiringYuan false 5 = 0 := by
  decide

end LocalRules.Grassroots
