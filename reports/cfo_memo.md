# CFO memo: Zippto Night Owl

**To:** CFO, Growth team  |  **From:** Mohammad, Data Analyst  |  **Date:** December 2026

## Decision
Do not scale night delivery as it runs today. End the free-delivery waiver now, pause night delivery in Gurugram and Hyderabad, and run a midnight-to-1 AM pilot in Bengaluru and Mumbai only.

## Evidence (cleaned delivered orders since launch, 28 Sep to 22 Nov)
1. **Night orders lose money.** 29,343 night orders earned **-₹21.52 each** (day orders: +₹97.17), a total of **-₹631,513** in 8 weeks. Refunds make it worse (-₹24.36 to -₹34.44 per order). No city is positive: Hyderabad -₹52.14, Gurugram -₹50.65, Mumbai -₹9.41, Bengaluru -₹1.77.
2. **The problem is the fixed store cost.** Before store cost a night order earns ₹48.71. But 16 stores x 56 nights x ₹2,300 = **₹2,060,800**, which is ₹70.23 per order. An average store-night has 32.7 orders and needs about 47 to break even.
3. **Free delivery does not build a habit.** It raised night orders per assigned user by **14.85%** (95% CI 10.1% to 19.9%), but conversion did not change (21.53% vs 21.18%, p = 0.38), the weekly lift fell from **36.6% in week 9 to about 0% in week 16**, and contribution per assigned user is **₹12.48 lower** (95% CI -14.16 to -10.80). After store cost, control orders earn -₹8.57 and free-delivery orders -₹32.69.

Growth's point is partly right: 85.72% of night customers order at night again. But that describes people who already like night delivery, and free delivery did not add more of them.

## Recommendation
1. Stop the free-delivery waiver (night fee back to ₹25 for everyone).
2. Pause night delivery in Gurugram and Hyderabad: they lose money in every hour, even at midnight (-₹13.41 and -₹10.68 per order).
3. Pilot 00:00-01:00 in Bengaluru and Mumbai, where that hour earns +₹19.16 and +₹14.45 per order if a one-hour store costs one quarter of ₹2,300. Continue only if margin per order stays at or above zero for 4 weeks.

## Risks and limitations
- The hour-level result assumes store cost falls with the hours a store is open. If it stays ₹2,300 per night, a shorter window makes the loss bigger. The overall -₹21.52 does not depend on this assumption.
- Only 8 weeks of data, and the free-delivery effect was still fading. Long-run behaviour is unknown.
- We did not test whether night orders replace day orders. Night margin counts them as extra orders; if they are partly shifted, the true result is worse.
- Costs come from the cost sheet (22% goods margin, rider cost by hour) and were taken as given. The official margin excludes refunds; the refund view is a sensitivity.
- Results depend on cleaning: 3,702 duplicate rows were removed and 102,224 UTC timestamps converted to IST before labelling orders night or day.