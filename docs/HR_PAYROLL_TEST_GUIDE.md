# HR & Payroll test walkthrough (demo data)

The script `scripts/seed_hr_demo_data.py` fills a **local test database** with a realistic
Diredawa Food Complex workforce, so you can follow every HR and payroll process end to end.

> **Demo data only — never run it on the live server.** It stops by itself if it finds
> employee `EMP-DFC-0001`, so it cannot be loaded twice.

```powershell
Get-Content scripts\seed_hr_demo_data.py | docker exec -i ddfsc-odoo-1 sh -c 'odoo shell -c /etc/odoo/odoo.conf --db_host=db --db_user=odoo --db_password="$PASSWORD" -d ddfsc --no-http'
```

## 1. Test logins

Password for the new test logins: **`Ddfsc@2026`** (test value, local DB only).
Existing logins (`gm`, `opm`, `pasta.op`, …) keep the passwords they already had; the script
only links them to their employee.

| Login | Person | What to test with it |
|---|---|---|
| `hirut.hr` | Hirut Wolde, HR & Administration Manager | Employees, time off approval, training, appraisals, disciplinary, records loans and advances for employees, loan HR approval |
| `yonas.finance` | Yonas Tadesse, Finance Manager | Payroll manager, loan Finance approval, write-off second approver, accounting |
| `mekdes.payroll` | Mekdes Haile, Senior Payroll Accountant | Prepares payroll batches and payslips |
| `selam.op` | Selam Tesfaye, Pasta Machine Operator | Employee view: *My Loans & Advances* (read-only; she cannot create a loan), own payslips, time-off requests |
| `pasta.op` | Hanna Mesfin, Pasta Shift Supervisor | Manager approval for her team |
| `gm` | Tewodros Alemayehu, General Manager | GM approvals (promotions, escalations) |

## 2. Company structure

- **Company:** Diredawa Food Complex, Sabian Industrial Zone, Dire Dawa. Currency ETB.
- **Departments:** General Management, then the units that report to it:
  - Finance & Accounts.
  - Human Resources & Administration, which includes Security & Safety.
  - Procurement & Supply.
  - Sales & Marketing.
  - Quality Control & Assurance.
  - Logistics & Transport.
  - Operations, which includes Flour Mill, Pasta & Macaroni, Bread & Bakery, Biscuit, Engineering & Maintenance, and Stores & Warehouse.
- **Working schedules:**
  - *Office 44h*: Mon–Fri 8:30–17:30, plus a Saturday half day.
  - *Production Shift A 48h*: Mon–Sat 06:00–14:00. Production staff use this schedule.
- **Job grades** G1–G10, each with a salary band (Payroll → Configuration → Job Grades / Salary Bands).
- **45 employees** (`EMP-DFC-0001` … `0045`). Each has a job, a manager and coach, a grade, a bank account (CBE, Awash, Dashen or Abyssinia), personal and emergency details, and a contract on the *DDFSC Ethiopian Monthly Payroll* structure.
- **Ethiopian public holidays** for 2026 and 2027.

## 3. How a payslip is calculated

Every payslip runs these rules in order:

| Code | Rule | How it is computed |
|---|---|---|
| BASIC | Basic salary | Salary in force for the period (from the compensation history) × the paid share of the month. Joining or leaving mid-month, and unpaid leave, reduce it. |
| TAX_ALLOW | Taxable allowance | For example housing, 15 % of basic, capped at 10,000. Managers only. |
| PEN_ALLOW | Taxable and pensionable allowance | Responsibility allowance of 2,500. Supervisors only. |
| NONTAX_ALLOW | Non-taxable allowance | Transport, 1,200 for everyone, up to the tax-exempt limit. |
| NONTAX_EXCESS | Excess over the exempt limit | The part above the limit, which becomes taxable. |
| OT_PAY | Overtime | Approved hours × (wage ÷ 208) × 1.5 |
| SHIFT_DIFF | Shift differential | 800 for production staff. |
| GROSS | Taxable gross | BASIC + taxable and pensionable allowances + OT + shift. |
| ET_PENSION_EE | Employee pension | 7 % × (BASIC + PEN_ALLOW) |
| ET_PAYE | Income tax | Band rate × GROSS − quick deduction (table below). |
| OTHER_DED | Approved deduction | For example the uniform replacement charge. |
| LOAN_DED | Loan repayment | The installment due, limited to the category's maximum % of net pay. |
| ADV_REC | Advance recovery | A purchase-advance recovery that Finance approved. |
| NET | Net pay | GROSS + NONTAX + deductions. |
| ET_PENSION_ER | Employer pension | 11 % × (BASIC + PEN_ALLOW). This is a company cost and is not deducted. |

**Income tax bands (monthly):**

| From | To | Rate | Deduction |
|---|---|---|---|
| 0 | 2,000 | 0 % | 0 |
| 2,000 | 4,000 | 15 % | 300 |
| 4,000 | 7,000 | 20 % | 500 |
| 7,000 | 10,000 | 25 % | 850 |
| 10,000 | 14,000 | 30 % | 1,350 |
| 14,000 | and above | 35 % | 2,050 |

### Worked examples (October 2026, already paid)

**Selam Tesfaye, Pasta Machine Operator, basic 9,500**

| Step | Amount |
|---|---|
| BASIC | 9,500.00 |
| Overtime: 3.5 h × (9,500 ÷ 208) × 1.5 | 239.78 |
| Shift differential | 800.00 |
| **GROSS** | **10,539.78** |
| Pension 7 % × 9,500 | −665.00 |
| PAYE: 10,539.78 × 30 % − 1,350 | −1,811.93 |
| Loan installment | −2,000.00 |
| Transport (not taxed) | +1,200.00 |
| **NET** | **7,262.85** |

**Hanna Mesfin, Pasta Shift Supervisor**
- She was promoted to G7 at 29,000, effective 1 Nov.
- Her **October** slip still uses **24,000**, because the compensation history keeps the old salary for past periods.
- Her **November** slip uses **29,000**.
- Her pension is 7 % × (24,000 + 2,500 responsibility) = 1,855.

**Ermias Tilahun, Baker**
- He joined on 15 Oct, so he is paid for 15 of the month's 27 working days (Mon–Sat).
- BASIC = 8,500 × 15/27 = 4,722.22.
- The tax-exempt transport limit follows the shorter month. The part above it (19.44) is taxed.

**Meseret Alemu, Packer**
- She took 3 days of unpaid leave (26–28 Oct).
- BASIC = 6,000 × 24/27 working days = 5,333.33.

**Mulu Kassa, Baker**
- Her emergency loan installment was 2,000, but the category limits loan deductions to 20 % of net pay.
- Only 1,760 was deducted. The 240 shortfall carries forward to later installments.

### November 2026 examples (computed, waiting for you)

| Employee | What the slip shows |
|---|---|
| Tewodros Alemayehu | Housing 10,000 (cap); PAYE at 35 % |
| Almaz Tadesse | On maternity leave from 2 Nov at full pay, so her BASIC is unchanged |
| Mohammed Ahmed | ADV_REC 1,750, the first of 2 approved recoveries of his purchase advance |
| Gashaw Tadesse | OTHER_DED 450 for a lost uniform and boots |
| Tamrat Bekele | Leaving on 30 Nov; LOAN_DED 2,000; exit settlement prepared |

## 4. Payroll runs to test

- **Salary October 2026 (Tikimt 2019 E.C.)**: closed.
  - All 45 slips are done, validated and approved.
  - Use it to read finished payslips, loan ledger entries and the accounting.
- **Salary November 2026 (Hidar 2019 E.C.)**: draft, with all 45 slips computed. **This is your exercise.**
  1. As `mekdes.payroll`, open the batch (Payroll → Payslips → Payslip Batches) and review some slips.
  2. Confirm the slips, then validate and approve the batch as `yonas.finance`, then close it.
  3. Check that loan installments for November change to *paid*.
  4. Check Payroll → Loans & Advances → Loan Balances afterwards.
  5. To see all slips recalculate, add an allowance or approve the pending bonus, then press *Compute Sheet* again.

## 5. Allowances, deductions and salary changes

- **Allowance policies** (Payroll → Allowance Policies):

  | Code | Amount | Who gets it |
  |---|---|---|
  | TRANSPORT | 1,200 | Everyone |
  | HOUSING | 15 % of basic, max 10,000 | Managers |
  | RESPONSIBILITY | 2,500 | Supervisors |
  | SHIFT_PROD | 800 | Production departments |
  | PERF_BONUS | 3,000, one-off | Selam and Eden approved; Nardos **pending**, so approve it and recompute her November slip |

- **Promotion & Compensation:**
  - Hanna's promotion is *applied*. Open her employee record and look at the compensation history.
  - Abdi Mohammed's salary revision to 14,000 (from Jan 2027, after his BSc) is *submitted*. Approve it to see the workflow.

## 6. Time off

- **Annual leave:** everyone has an allocation of 16 days + 1 day per 2 years of service (Proclamation 1156/2019).
- **Approved leave:**

  | Employee | Leave | Dates |
  |---|---|---|
  | Tesfaye Gebre | Annual | 12–16 Oct |
  | Liya Abate | Sick | 20–21 Oct |
  | Meseret Alemu | Unpaid | 26–28 Oct (reduces pay) |
  | Almaz Tadesse | Maternity, 120 days | From 2 Nov |
  | Habtamu Wondimu | Paternity | 4–6 Nov |
  | Bereket Yohannes | Marriage | 9–11 Nov |
  | Mohammed Ahmed | Bereavement | 16–18 Nov |
  | Fikadu Lemma | Annual | 23–27 Nov |

- **Waiting for approval** (approve as `hirut.hr`):
  - Bethlehem Desta, annual leave 21–31 Dec;
  - Senait Gebremedhin, unpaid leave 7–8 Dec.
- **Try this:** approve Senait's unpaid leave, create a December batch, and see her BASIC go down.

## 7. Attendance and overtime

- The overtime policy is *DFC Overtime Policy 2026* (at least 30 minutes; 1.5×; 208 standard hours).
- **Approved overtime:**
  - Selam 3.5 h, Yared 8.5 h, Habtamu 5.08 h, Girma 8 h and Bereket 6 h in October;
  - Tesfaye 2.5 h in November.
- **Waiting for approval:** Mulu, 2 h on 10 Nov. Approve it, then recompute her November slip.

## 8. Training, performance, disciplinary

- **Training:**
  - 8 courses: GMP & Food Hygiene (EFDA), HACCP Level 2, ISO 22000 Internal Auditor, Fire Safety, Forklift, First Aid, and others.
  - 6 sessions: 4 completed with scores and certificates, 2 scheduled.
  - 5 training requests in different states.
- **Performance:**
  - Templates: *Production Operator*, *Supervisor / Section Head* and *Office & Support Staff*.
  - The 2026 H1 cycle is closed with final ratings.
  - H2 is open with evaluations at different stages and goals set.
- **Disciplinary:** 7 offence types and 6 cases at different stages, for example:
  - Ayana Tolosa: repeated lateness, closed with a warning;
  - Meseret Alemu: hygiene violation, at the hearing stage;
  - Gashaw Tadesse: sleeping on duty, under investigation;
  - Tamrat Bekele: absence without notice, waiting for his response;
  - Nardos Bekele: safety violation, closed with corrective action;
  - Fikadu Lemma: insubordination, draft (newly reported).

## 9. Loans and purchase advances

**Categories** (Payroll → Loans & Advances → Configuration):

| Category | Rules |
|---|---|
| Staff Loan | Up to 3 months' basic; 12 months; max 30 % of net; a shortfall goes to the next installment |
| Emergency Loan | Max 20 % of net; a shortfall becomes a new installment; HR → Finance route |
| Purchase Advance | Settle within 7 days; new advances blocked while one is overdue; escalation to Yonas |
| Travel / Per Diem Advance | Settle within 5 days of return; Finance route |

**Records**, one per state, so you can follow each flow:

| Type | Employee | State | What to look at |
|---|---|---|---|
| Loan | Selam Tesfaye | Disbursed, 15,000 | Custom schedule (2,000 × 2, then 3,000); October installment paid |
| Loan | Kebede Mulugeta | Disbursed, 36,000 | 12 × 3,000 |
| Loan | Mulu Kassa | Disbursed, 8,000 | Emergency loan; deduction limited, shortfall carried forward |
| Loan | Tamrat Bekele | Disbursed, 20,000 | Leaving 30 Nov; exit settlement (payroll + cash) |
| Loan | Liya Abate | Approved | Disburse it as Finance (enter the bank reference) |
| Loan | Bethlehem Desta | Waiting for the manager | Approve it through manager → HR → Finance |
| Loan | Yared Ayalew | Draft | HR recorded it; submit it as `hirut.hr` |
| Loan | Biruk Mengistu | Rejected | Rejection reason recorded |
| Advance | Rahel Tesfaye | Partially settled | Receipts: one approved, one waiting for review |
| Advance | Getnet Ayele | **Overdue**, 8,500 open | Blocks new advances; reminders and escalation |
| Advance | Ibrahim Yusuf | Settled | Receipts + cash returned |
| Advance | Mohammed Ahmed | Disbursed | Finance-approved payroll recovery, 2 × 1,750 from 25 Nov |
| Advance | Senait Gebremedhin | Disbursed | Deadline extended to 5 Dec, with the reason in the audit trail |

Accounting: staff loan receivable 128100, advance receivable 128200, write-off expense 643000,
and the Bank journal. Each disbursement, repayment and settlement posts a journal entry that you can
open from the loan's ledger tab.

## 10. Payroll accounting

When a payslip is confirmed, it posts a journal entry to the **Salaries** journal.
The accounts are set in Payroll → Configuration → Settings → **Payroll Accounting**. Saving that screen writes them onto the salary rules.

| Payslip line | Account | Side |
|---|---|---|
| Basic, allowances, overtime, shift | 630000 Salary Expenses | Dr |
| Employer pension 11 % | 631000 Employer Pension Contribution | Dr |
| Employee pension 7 % and employer pension 11 % | 231200 Pension Contribution Payable (POESSA) | Cr |
| Income tax | 231100 Employment Income Tax Payable (PAYE) | Cr |
| Loan repayment / advance recovery | The loan category's receivable (128100 / 128200), with the employee as partner | Cr |
| Other deductions | 630000 (reduces the cost) | Cr |
| Net pay | 230000 Salary Payable (cleared when salaries are paid by bank) | Cr |

**October 2026** posted 45 entries:

| | Amount (ETB) |
|---|---|
| Salary expense | 1,090,840.34 |
| Employer pension | 104,902.11 |
| PAYE | 278,137.40 |
| Pension payable | 171,658.00 |
| Loans recovered | 8,760.00 |
| **Net salaries payable** | **737,187.05** |

Each payslip shows its entry in the *Accounting Entry* field.

**Payslips confirmed before the accounts were set** have no entry. Select them in the payslip list, then choose Action → **Post to Accounting**. This also works on a closed batch; only the journal-entry link is written.

## 11. Suggested end-to-end test order

1. As `hirut.hr`, record a purchase advance for Selam Tesfaye (Payroll → Loans & Advances → New) and submit it. Approve it as her manager, HR and Finance, then disburse it. Sign in as `selam.op` to see it under *My Loans & Advances*, read-only.
2. As `hirut.hr`, add Selam's receipt on the advance's *Receipts* tab and submit it. Approve it as Finance and watch the balance go down.
3. As `hirut.hr`, approve the pending leave requests and overtime, and the pending bonus.
4. As `mekdes.payroll`, recompute the November batch. As `yonas.finance`, confirm, validate and close it.
5. Check the Loan Balances report, and the payslip journal entries in Accounting → Salaries journal.
6. Complete Tamrat Bekele's exit settlement. Check that his final pay recovers his loan only up to the limit, with the rest collected in cash.
