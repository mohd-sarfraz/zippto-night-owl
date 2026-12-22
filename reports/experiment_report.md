# Experiment readout (M4): free night delivery vs control

**Design.** 42,000 users were assigned on 28 Sep 2026: 21,098 to free delivery, 20,902 to control. Free-delivery users pay no delivery fee on night orders (control pays ₹25); day orders cost ₹15 for both groups. **Unit of analysis = the assigned user**, including the users who never ordered. Outcomes cover night orders delivered since launch (8 weeks). The analysis is intention-to-treat: every user stays in the group they were assigned to.

## 1. Was the randomisation balanced?

| Check | Free | Control | p-value |
|---|---|---|---|
| Group size (expected 21,000 each) | 21,098 | 20,902 | 0.341 |
| Orders per user before launch | 3.408 | 3.414 | 0.826 |
| City mix | | | 0.492 |
| Account age (days) | 253.6 | 256.6 | 0.009 |

Size, past ordering and city are balanced. Account age differs by about 3 days on an average of about 255. That could be chance or a small quirk of the assignment; the difference is small, and **adjusting for account age, pre-launch orders and city leaves the effect unchanged** (+0.0968 vs +0.0966 night orders per user).

## 2. Results (night orders since launch, per assigned user)

| Metric | Free | Control | Difference | 95% CI | p-value |
|---|---|---|---|---|---|
| Conversion (share with 1+ night order) | 21.53% | 21.18% | +0.35 pts | -0.43 to +1.14 pts | 0.377 |
| Night orders per assigned user | 0.7467 | 0.6501 | +0.0966 (**+14.85%**) | +0.0670 to +0.1262 | 1.7e-10 |
| Lift in orders per user | | | +14.85% | +10.10% to +19.93% (bootstrap) | |
| Orders per user who ordered | 3.469 | 3.070 | | | |
| AOV of night orders | ₹475.54 | ₹474.54 | +₹0.99 | -₹4.21 to +₹6.19 | 0.708 |
| Contribution per night order (before store cost) | ₹37.26 | ₹61.99 | | | |
| **Contribution per assigned user (before store cost)** | ₹27.82 | ₹40.30 | **-₹12.48** | -₹14.16 to -₹10.80 | 5.5e-48 |

**What this says.** Free delivery did not produce a detectable increase in the share of users who try night delivery (the difference is within chance). It made the people who already used it order more often. Basket size did not change.

**Why margin falls.** Per user, the extra orders add about ₹6.19, but the waived fee costs about ₹18.67 (0.7467 orders x ₹25). Net: -₹12.48 per assigned user. (These two pieces are derived from the table above.) For free delivery to match the control group's contribution, each assigned user would need to place about 1.08 night orders (a 66% lift), because each free-delivery order earns only ₹37.26. It produced 0.7467 orders per user (a 14.85% lift).

## 3. Novelty effect

| Week | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
|---|---|---|---|---|---|---|---|---|
| Control orders/user | 0.0794 | 0.0789 | 0.0851 | 0.0790 | 0.0801 | 0.0815 | 0.0819 | 0.0843 |
| Free orders/user | 0.1084 | 0.1003 | 0.0954 | 0.0904 | 0.0883 | 0.0917 | 0.0880 | 0.0842 |
| Lift | +36.6% | +27.2% | +12.0% | +14.4% | +10.2% | +12.5% | +7.5% | -0.03% |

Control stays flat while the free group falls towards it. In a regression with a group x week term, the treatment effect shrinks by **0.0034 orders per user each week (p = 5e-14)**. The headline 14.85% is an average of a decaying effect, and by week 16 the effect is about zero. The data does not support the claim that free delivery builds a lasting habit.

## 4. Why this result could be wrong

- **Not enough time.** 8 weeks is short. The effect was still moving, so we cannot tell whether it settles at zero, below zero or above it.
- **Assignment quirks.** Group sizes and account age are slightly off. The adjusted estimate is the same, which is reassuring, but I cannot prove the assignment was perfectly random.
- **Many metrics tested.** Conversion, frequency, AOV, margin and weekly lifts were all examined. The main findings (frequency, margin, decay) have very small p-values and survive any reasonable correction, but the individual weekly lifts have no confidence intervals and should be read as a trend, not as separate tests.
- **AOV is conditional.** AOV is measured only on people who ordered, so the two groups of orderers may differ. It is descriptive, not a clean causal estimate.
- **Cannibalisation and spillover are not measured.** We did not check whether free night delivery moved orders from day to night or changed day behaviour, and users in the same household or area may have influenced each other.
- **Margin excludes fixed store cost.** Store cost (₹2,300 per store-night) is shared by both groups and does not change with the treatment, so it is left out of the comparison. It is included in the overall night margin of -₹21.52.
- **Costs come from the cost sheet** (22% goods margin, rider cost by hour), which I took as given.

## 5. Conclusion

Free delivery raises night order frequency in the short run (+14.85%), but the effect fades by week 16, shows no detectable increase in the number of users who try night delivery, and reduces contribution by about ₹12.48 per assigned user. Evidence favours ending the fee waiver.