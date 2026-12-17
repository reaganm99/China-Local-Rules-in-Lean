import Std

/-!
# 苏州两地污水处理费的用水量核定和周期

只对已确认适用当地办法、需要缴费的单一水源建模。用水量按同一时间段、
同一最小体积单位表示，额定流量按每小时计，天数取完整日。读数表示本期用量。
昆山的“计征”和吴江的“收取”分开定义。周期标签相同不表示征收程序相同。

原文、版本及适用限制见 data/county.json。
-/

namespace LocalRules.County

/-- 同时保留两类记录，避免假定水务部门抄表量必然等于仪表显示量。 -/
inductive Meter where
  | absent
  | faulty (staleReading : Nat)
  | working (authorityReading displayReading : Nat)

inductive Source where
  | publicSupply (supplierReading : Nat)
  | ownSupply (meter : Meter) (ratedPerHour : Nat)

inductive Period where
  | monthly
  | quarterly
  deriving DecidableEq

/- 昆政规〔2025〕5号附件1-1《昆山市污水处理费征收使用管理办法》第六条。 -/
def kunshanVolume (days : Nat) : Source → Nat
  | .publicSupply n => n
  | .ownSupply (.working n _) _ => n
  | .ownSupply .absent rate | .ownSupply (.faulty _) rate => rate * 24 * days

def kunshanAssessment : Source → Period
  | .publicSupply _ => .monthly
  | .ownSupply _ _ => .quarterly

theorem kunshanQuarterlyIff (s : Source) :
    kunshanAssessment s = .quarterly ↔ ∃ m r, s = .ownSupply m r := by
  cases s <;> simp [kunshanAssessment]

theorem kunshanFaultyEqualsAbsent (days rate stale : Nat) :
    kunshanVolume days (.ownSupply (.faulty stale) rate) =
      kunshanVolume days (.ownSupply .absent rate) := by
  rfl

/- 吴政规字〔2022〕1号《苏州市吴江区污水处理费征收使用管理办法》第八、九条。 -/
def wujiangVolume (days : Nat) : Source → Nat
  | .publicSupply n => n
  | .ownSupply (.working _ n) _ => n
  | .ownSupply .absent rate | .ownSupply (.faulty _) rate => rate * 24 * days

def wujiangCollection : Source → Period
  | .publicSupply _ | .ownSupply _ _ => .monthly

theorem wujiangMonthly (s : Source) : wujiangCollection s = .monthly := by
  cases s <;> rfl

theorem wujiangFaultyExtraDay (days rate stale : Nat) :
    wujiangVolume (days + 1) (.ownSupply (.faulty stale) rate) =
      wujiangVolume days (.ownSupply (.faulty stale) rate) + rate * 24 := by
  simp [wujiangVolume, Nat.mul_add]

/-- 对同一段时间比较两地的核量算法，分歧只可能来自正常计量时的两类读数。 -/
theorem volumeDisagreementIff (days : Nat) (s : Source) :
    kunshanVolume days s ≠ wujiangVolume days s ↔
      ∃ a b r, s = .ownSupply (.working a b) r ∧ a ≠ b := by
  cases s with
  | publicSupply => simp [kunshanVolume, wujiangVolume]
  | ownSupply m r => cases m <;> simp [kunshanVolume, wujiangVolume, and_assoc]

/-- 正常显示零与仪表失灵的处理不同。以额定每小时一个单位、一天为例。 -/
theorem wujiangZeroIsAReading :
    wujiangVolume 1 (.ownSupply (.working 0 0) 1) = 0 ∧
    wujiangVolume 1 (.ownSupply (.faulty 0) 1) = 24 := by
  decide

end LocalRules.County
