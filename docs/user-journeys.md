# User journeys

All example values in this prototype must be synthetic.

## 1. Create a profile

1. Open **Profile** and review the synthetic/demo-data notice.
2. Enter a profile name, monthly income, liquid savings, expenses, optional
   subscription/EMI, and a savings goal.
3. Save the profile and confirm the selected profile summary displays INR
   amounts.
4. Switch to **Dashboard** to review its derived metrics.

**Expected behavior:** invalid names, a goal amount below its already-saved
amount, or an incomplete EMI are reported without saving. Profiles are
currently created as new records; editing/deleting is not part of this
prototype.

## 2. Understand financial health

1. Open **Dashboard** for the selected profile.
2. Review income, expense-to-income, savings rate, EMI-to-income, and emergency
   fund coverage.
3. If EMI-to-income is above 40%, note the threshold flag.
4. Inspect the score breakdown and charts for expenses, 12-month baseline cash
   flow, and goal progress.
5. Read the assumptions and educational-use disclaimer before interpreting the
   projection.

**Expected behavior:** ratios are unavailable when income is zero; an
emergency-fund ratio is unavailable when there are no essential outflows.
The score is an educational heuristic, not a financial rating.

## 3. Explore a decision

1. Open **Simulator** and choose a purchase, subscription, new EMI, income
   change, or variable-expense cut.
2. Enter the proposal and, for purchase cases, rate and tenure. Choose a
   12–24 month horizon and optional stress cases.
3. Select **Simulate** and review the outcome table and balance chart.
4. Optionally open **Plain-language explanation**. If Claude is not configured
   or the request fails validation, use the deterministic results and fallback
   message instead.

**Expected behavior:** the proposal is saved with each calculated variant;
negative balances, interest, and goal delays are outputs, not advice about what
to do.

## 4. Compare saved variants

1. Run one or more simulations first.
2. Open **Compare** and choose up to four saved variants for the active profile.
3. Review the side-by-side horizon, minimum balance, first negative month,
   interest, goal delays, and balance chart.
4. Interpret the differences neutrally; the app does not rank or recommend a
   variant.

## 5. Ask a financial-literacy question

1. Open **Learn** and read the notice that profile values may be sent to
   Anthropic when configured.
2. Ask a general question about a financial concept or the selected profile.
3. Review the answer, core glossary, and disclaimer.
4. For investment picks, tax/legal advice, or guaranteed returns, expect a
   refusal. Without valid provider setup, expect a deterministic fallback.

**Privacy expectation:** the prototype is for synthetic/demo values only.
