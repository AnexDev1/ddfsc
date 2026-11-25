"""DEMO / TEST DATA ONLY — never run on the live server database.

Fills an Odoo database with a realistic Dire Dawa food-factory workforce so HR,
time off, overtime, training, performance, disciplinary, payroll and the new
loans & advances can be tested end to end.

Run (local Docker):
    docker exec -i ddfsc-odoo-1 sh -c 'odoo shell -c /etc/odoo/odoo.conf --db_host=db \
        --db_user=odoo --db_password="$PASSWORD" -d DBNAME --no-http --http-port=8079' \
        < scripts/seed_hr_demo_data.py

Everything goes through the normal approval actions, as a user would do it.
It stops without changes if the demo employees already exist (EMP-DFC-0001).
"""
import random
from datetime import date, datetime, timedelta

from dateutil.relativedelta import relativedelta

import pytz

random.seed(2026)
TZ = "Africa/Addis_Ababa"
LOCAL = pytz.timezone(TZ)
PASSWORD = "Ddfsc@2026"  # local test accounts only, see docs/HR_PAYROLL_TEST_GUIDE.md
company = env.company
Employee = env["hr.employee"].with_context(tracking_disable=True, mail_create_nolog=True)


def log(*args):
    print("SEED", *args)


def keep(model, vals):
    fields_ = env[model]._fields
    return {key: value for key, value in vals.items() if key in fields_}


def utc(day, hour, minute=0):
    return LOCAL.localize(datetime.combine(day, datetime.min.time()).replace(hour=hour, minute=minute)) \
        .astimezone(pytz.utc).replace(tzinfo=None)


if Employee.with_context(active_test=False).search_count([("employee_number", "=", "EMP-DFC-0001")]):
    log("STOP: demo data already loaded (EMP-DFC-0001 exists). Nothing changed.")
    raise SystemExit

company.write({"name": company.name, "street": "Sabian Industrial Zone, Kebele 05", "city": "Dire Dawa",
               "phone": "+251 25 111 2345", "email": "info@ddfoodcomplex.et",
               "website": "https://www.ddfoodcomplex.et"})
ethiopia = env.ref("base.et")

# ---------------------------------------------------------------------------- working schedules
Calendar = env["resource.calendar"]


def calendar(name, days, blocks):
    lines = []
    for day in days:
        for start, end, period in blocks(day):
            lines.append((0, 0, {"name": "%s %s" % (["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][day], period),
                                 "dayofweek": str(day), "hour_from": start, "hour_to": end, "day_period": period}))
    return Calendar.create({"name": name, "tz": TZ, "company_id": company.id, "attendance_ids": lines,
                            "hours_per_day": 8})


office_cal = calendar("DFC Office 44h (Mon–Fri 8:30–17:30, Sat half day)", range(6), lambda d: (
    [(8.5, 12.5, "morning"), (12.5, 13.5, "lunch"), (13.5, 17.5, "afternoon")] if d < 5 else [(8.5, 12.5, "morning")]))
shift_cal = calendar("DFC Production Shift A 48h (Mon–Sat 06:00–14:00)", range(6), lambda d: (
    [(6, 10, "morning"), (10, 10.5, "lunch"), (10.5, 14.5, "afternoon")]))
log("calendars", office_cal.name, shift_cal.name)

# ---------------------------------------------------------------------------- departments & jobs
Dept = env["hr.department"]


def dept(name, parent=None):
    return Dept.create({"name": name, "parent_id": parent.id if parent else False, "company_id": company.id})


d_gm = dept("General Management")
d_fin = dept("Finance & Accounts", d_gm)
d_hr = dept("Human Resources & Administration", d_gm)
d_proc = dept("Procurement & Supply", d_gm)
d_sales = dept("Sales & Marketing", d_gm)
d_ops = dept("Operations", d_gm)
d_mill = dept("Flour Mill", d_ops)
d_pasta = dept("Pasta & Macaroni", d_ops)
d_bread = dept("Bread & Bakery", d_ops)
d_biscuit = dept("Biscuit", d_ops)
d_maint = dept("Engineering & Maintenance", d_ops)
d_store = dept("Stores & Warehouse", d_ops)
d_qc = dept("Quality Control & Assurance", d_gm)
d_log = dept("Logistics & Transport", d_gm)
d_sec = dept("Security & Safety", d_hr)
PRODUCTION = (d_mill, d_pasta, d_bread, d_biscuit)

Job = env["hr.job"]
jobs = {}


def job(name, department):
    jobs[name] = Job.create({"name": name, "department_id": department.id, "company_id": company.id})
    return jobs[name]


# ---------------------------------------------------------------------------- grades & salary bands
Grade = env["ddfsc.job.grade"]
Band = env["ddfsc.salary.band"]
grade = {}
for code, name, low, mid, high in [
    ("G1", "Entry / Unskilled", 4000, 5500, 7000), ("G2", "Semi-skilled", 6000, 7500, 9000),
    ("G3", "Skilled Operator / Technician", 8500, 10500, 12500), ("G4", "Officer", 11000, 14000, 17000),
    ("G5", "Senior Officer / Specialist", 15000, 19000, 23000), ("G6", "Supervisor", 20000, 25000, 30000),
    ("G7", "Section Head", 28000, 36000, 44000), ("G8", "Department Manager", 40000, 50000, 60000),
    ("G9", "Senior Manager", 55000, 67000, 80000), ("G10", "Executive", 80000, 95000, 110000)]:
    grade[code] = Grade.create({"name": "%s – %s" % (code, name), "code": code, "sequence": int(code[1:]),
                                "company_id": company.id})
    Band.create({"grade_id": grade[code].id, "minimum_salary": low, "midpoint_salary": mid, "maximum_salary": high,
                 "date_from": date(2026, 1, 1), "company_id": company.id,
                 "note": "Approved by the Board, salary scale 2026."})


def grade_for(wage):
    for code, top in (("G1", 7000), ("G2", 9000), ("G3", 12500), ("G4", 17000), ("G5", 23000), ("G6", 30000),
                      ("G7", 44000), ("G8", 60000), ("G9", 80000)):
        if wage <= top:
            return grade[code]
    return grade["G10"]


# ---------------------------------------------------------------------------- employees
# name, sex, job, department, wage, hired, manager-key, user login, shift worker
ROWS = [
    ("gm", "Tewodros Alemayehu", "m", "General Manager", d_gm, 95000, date(2016, 3, 1), None, "gm", False),
    ("sec", "Meron Getachew", "f", "Executive Secretary", d_gm, 14500, date(2019, 9, 2), "gm", None, False),
    ("fm", "Yonas Tadesse", "m", "Finance Manager", d_fin, 58000, date(2017, 7, 10), "gm", "yonas.finance", False),
    ("pacc", "Mekdes Haile", "f", "Senior Payroll Accountant", d_fin, 26000, date(2020, 1, 6), "fm", "mekdes.payroll", False),
    ("acc", "Liya Abate", "f", "Accountant", d_fin, 17500, date(2022, 4, 4), "fm", None, False),
    ("cash", "Biruk Mengistu", "m", "Cashier", d_fin, 12000, date(2021, 11, 15), "fm", None, False),
    ("hrm", "Hirut Wolde", "f", "HR & Administration Manager", d_hr, 52000, date(2018, 2, 12), "gm", "hirut.hr", False),
    ("hro", "Samuel Kebede", "m", "HR Officer", d_hr, 16500, date(2021, 6, 1), "hrm", None, False),
    ("tro", "Tigist Assefa", "f", "Training & Development Officer", d_hr, 15500, date(2023, 3, 13), "hrm", None, False),
    ("clean", "Aster Mamo", "f", "Cleaner", d_hr, 4200, date(2020, 8, 3), "hro", None, False),
    ("proc", "Getnet Ayele", "m", "Procurement Head", d_proc, 42000, date(2018, 10, 1), "gm", None, False),
    ("buyer", "Rahel Tesfaye", "f", "Purchaser", d_proc, 14000, date(2022, 2, 7), "proc", None, False),
    ("sm", "Dawit Girma", "m", "Sales & Marketing Manager", d_sales, 48000, date(2019, 5, 6), "gm", None, False),
    ("so", "Bethlehem Desta", "f", "Sales Officer", d_sales, 13500, date(2023, 1, 9), "sm", None, False),
    ("rep", "Fikadu Lemma", "m", "Sales Representative", d_sales, 10500, date(2024, 4, 1), "sm", None, False),
    ("opm", "Abebe Bekele", "m", "Operation Manager", d_ops, 68000, date(2016, 6, 1), "gm", "opm", False),
    ("mills", "Kebede Mulugeta", "m", "Mill Shift Supervisor", d_mill, 24000, date(2017, 1, 16), "opm", "mill.op", True),
    ("miller", "Tesfaye Gebre", "m", "Miller", d_mill, 11000, date(2019, 3, 4), "mills", None, True),
    ("milla", "Ayana Tolosa", "m", "Miller Assistant", d_mill, 7600, date(2023, 8, 14), "mills", None, True),
    ("mpack", "Chaltu Gemechu", "f", "Packer", d_mill, 6000, date(2024, 2, 5), "mills", None, True),
    ("pastas", "Hanna Mesfin", "f", "Pasta Shift Supervisor", d_pasta, 24000, date(2018, 4, 2), "opm", "pasta.op", True),
    ("pop1", "Selam Tesfaye", "f", "Pasta Machine Operator", d_pasta, 9500, date(2021, 5, 3), "pastas", "selam.op", True),
    ("pop2", "Yared Ayalew", "m", "Pasta Machine Operator", d_pasta, 9200, date(2022, 9, 12), "pastas", None, True),
    ("ppack", "Meseret Alemu", "f", "Packer", d_pasta, 6000, date(2023, 10, 2), "pastas", None, True),
    ("breads", "Solomon Asfaw", "m", "Bakery Shift Supervisor", d_bread, 23000, date(2019, 2, 18), "opm", "bread.op", True),
    ("baker1", "Mulu Kassa", "f", "Baker", d_bread, 8800, date(2020, 12, 7), "breads", None, True),
    ("baker2", "Ermias Tilahun", "m", "Baker", d_bread, 8500, date(2026, 10, 15), "breads", None, True),
    ("bisc", "Zewditu Haile", "f", "Biscuit Shift Supervisor", d_biscuit, 23000, date(2019, 6, 10), "opm", "biscuit.op", True),
    ("bop", "Nardos Bekele", "f", "Biscuit Line Operator", d_biscuit, 8600, date(2022, 1, 17), "bisc", None, True),
    ("oven", "Habtamu Wondimu", "m", "Oven Operator", d_biscuit, 9000, date(2021, 7, 5), "bisc", None, True),
    ("bpack", "Almaz Tadesse", "f", "Packer", d_biscuit, 6000, date(2022, 11, 21), "bisc", None, True),
    ("mh", "Mesfin Abera", "m", "Maintenance Head", d_maint, 46000, date(2017, 9, 4), "opm", None, False),
    ("mech", "Girma Tafesse", "m", "Plant Mechanic", d_maint, 15500, date(2018, 12, 3), "mh", "mechanic", False),
    ("elec", "Bereket Yohannes", "m", "Electrician", d_maint, 14500, date(2020, 3, 16), "mh", None, False),
    ("store", "Wondwossen Ayalew", "m", "Store Manager", d_store, 30000, date(2018, 5, 14), "opm", "store.manager", False),
    ("keeper", "Senait Gebremedhin", "f", "Store Keeper", d_store, 10500, date(2021, 2, 1), "store", None, False),
    ("qch", "Rediet Alemayehu", "f", "QC & Improvement Service Head", d_qc, 45000, date(2018, 8, 20), "gm", "qc.head", False),
    ("qca", "Eden Tsegaye", "f", "Assistant Quality Controller", d_qc, 13500, date(2022, 6, 6), "qch", "qc.assistant", False),
    ("lab", "Abdi Mohammed", "m", "Laboratory Technician", d_qc, 12000, date(2023, 4, 3), "qch", None, False),
    ("ts", "Ibrahim Yusuf", "m", "Transport Supervisor", d_log, 20000, date(2019, 10, 7), "gm", None, False),
    ("drv1", "Mohammed Ahmed", "m", "Truck Driver", d_log, 10000, date(2020, 9, 14), "ts", None, False),
    ("drv2", "Tamrat Bekele", "m", "Truck Driver", d_log, 9500, date(2021, 4, 12), "ts", None, False),
    ("safety", "Fatuma Ali", "f", "Safety Officer", d_sec, 15000, date(2022, 7, 4), "hrm", None, False),
    ("grd1", "Kedir Hassen", "m", "Security Guard", d_sec, 5200, date(2019, 1, 7), "safety", None, False),
    ("grd2", "Gashaw Tadesse", "m", "Security Guard", d_sec, 5000, date(2024, 6, 3), "safety", None, False),
]
SEX_FIELD = "sex" if "sex" in Employee._fields else "gender"
STREETS = ["Kezira", "Sabian", "Megala", "Ganda Kore", "Dechatu", "Legehare", "Addis Ketema", "Gendekore", "Number One"]
BANKS = [env["res.bank"].create({"name": name, "bic": bic, "country": ethiopia.id})
         for name, bic in (("Commercial Bank of Ethiopia", "CBETETAA"), ("Awash Bank", "AWINETAA"),
                           ("Dashen Bank", "DASHETAA"), ("Bank of Abyssinia", "ABYSETAA"))]
users = {}
emp = {}
structure = env.ref("ddfsc_payroll.structure_ethiopian_monthly")
for index, (key, name, sex, title, department, wage, hired, manager, login, shift) in enumerate(ROWS, start=1):
    first = name.split()[0].lower()
    if title not in jobs:
        job(title, department)
    birth_year = hired.year - random.randint(22, 38)
    vals = keep("hr.employee", {
        "name": name, SEX_FIELD: "male" if sex == "m" else "female", "employee_number": "EMP-DFC-%04d" % index,
        "department_id": department.id, "job_id": jobs[title].id, "job_title": title, "company_id": company.id,
        "work_email": "%s.%s@ddfoodcomplex.et" % (first, name.split()[1].lower()),
        "work_phone": "+251 25 111 %04d" % (2300 + index), "mobile_phone": "+251 91%d %03d %03d" % (
            random.randint(1, 9), random.randint(100, 999), random.randint(100, 999)),
        "private_phone": "+251 92%d %03d %03d" % (random.randint(1, 9), random.randint(100, 999), random.randint(100, 999)),
        "private_street": "%s, Kebele %02d, House %d" % (random.choice(STREETS), random.randint(1, 9), random.randint(10, 999)),
        "private_city": "Dire Dawa", "private_country_id": ethiopia.id, "country_id": ethiopia.id,
        "birthday": date(birth_year, random.randint(1, 12), random.randint(1, 28)),
        "place_of_birth": random.choice(["Dire Dawa", "Harar", "Addis Ababa", "Jijiga", "Adama", "Dessie", "Bahir Dar"]),
        "identification_id": "%04d %04d %04d" % (random.randint(1000, 9999), random.randint(1000, 9999), random.randint(1000, 9999)),
        "marital": random.choice(["single", "married", "married"]), "children": random.randint(0, 3),
        "emergency_contact": random.choice(["Almaz", "Kidist", "Bekele", "Hailu", "Zenebech", "Mulugeta"]) + " " + name.split()[1],
        "emergency_phone": "+251 91%d %03d %03d" % (random.randint(1, 9), random.randint(100, 999), random.randint(100, 999)),
        "certificate": "master" if wage >= 45000 else "bachelor" if wage >= 13000 else "graduate" if wage >= 9000 else "other",
        "biometric_user_id": str(1000 + index), "tz": TZ, "km_home_work": random.randint(2, 14),
        "ddfsc_job_grade_id": grade_for(wage).id,
    })
    employee = Employee.create(vals)
    employee.version_id.write(keep("hr.version", {
        "wage": wage, "struct_id": structure.id, "contract_date_start": hired, "date_version": hired,
        "resource_calendar_id": (shift_cal if shift else office_cal).id,
    }))
    partner = employee.work_contact_id
    if partner and "bank_account_id" in Employee._fields:
        bank_account = env["res.partner.bank"].create({
            "partner_id": partner.id, "bank_id": random.choice(BANKS).id,
            "acc_number": "1000%09d" % random.randint(100000000, 999999999), "allow_out_payment": True,
        } if "allow_out_payment" in env["res.partner.bank"]._fields else {
            "partner_id": partner.id, "bank_id": random.choice(BANKS).id,
            "acc_number": "1000%09d" % random.randint(100000000, 999999999)})
        employee.bank_account_id = bank_account
    emp[key] = employee
for key, name, sex, title, department, wage, hired, manager, login, shift in ROWS:
    if manager:
        emp[key].parent_id = emp[manager]
        emp[key].coach_id = emp[manager]
for department, head in ((d_gm, "gm"), (d_fin, "fm"), (d_hr, "hrm"), (d_proc, "proc"), (d_sales, "sm"), (d_ops, "opm"),
                         (d_mill, "mills"), (d_pasta, "pastas"), (d_bread, "breads"), (d_biscuit, "bisc"),
                         (d_maint, "mh"), (d_store, "store"), (d_qc, "qch"), (d_log, "ts"), (d_sec, "safety")):
    department.manager_id = emp[head]
log("employees", len(emp))

# ---------------------------------------------------------------------------- users (logins)
Users = env["res.users"].with_context(no_reset_password=True)
group = env.ref
ROLE_GROUPS = {
    "hirut.hr": ["hr.group_hr_manager", "hr_holidays.group_hr_holidays_manager",
                 "hr_attendance.group_hr_attendance_manager", "payroll.group_payroll_user"],
    "yonas.finance": ["hr.group_hr_user", "payroll.group_payroll_manager", "account.group_account_manager"],
    "mekdes.payroll": ["hr.group_hr_user", "payroll.group_payroll_manager", "account.group_account_user"],
    "selam.op": [],
}
for key, name, sex, title, department, wage, hired, manager, login, shift in ROWS:
    if not login:
        continue
    user = Users.with_context(active_test=False).search([("login", "=", login)], limit=1)
    if not user:
        groups = [group("base.group_user")] + [group(xmlid) for xmlid in ROLE_GROUPS.get(login, [])]
        user = Users.create({"name": name, "login": login, "email": emp[key].work_email, "tz": TZ,
                             "group_ids": [(6, 0, [g.id for g in groups])], "password": PASSWORD})
    else:
        user.write({"tz": TZ})
    if user.employee_ids and user.employee_ids != emp[key]:
        user.employee_ids.filtered(lambda e: e != emp[key]).write({"user_id": False})
    emp[key].user_id = user
    users[login] = user
log("users", sorted(users))

# ---------------------------------------------------------------------------- public holidays
Holiday = env["ddfsc.public.holiday"]
for day, name in [
    (date(2026, 1, 7), "Ethiopian Christmas (Genna)"), (date(2026, 1, 19), "Epiphany (Timket)"),
    (date(2026, 3, 2), "Victory of Adwa"), (date(2026, 3, 20), "Eid al-Fitr"),
    (date(2026, 4, 10), "Ethiopian Good Friday (Siklet)"), (date(2026, 4, 12), "Ethiopian Easter (Fasika)"),
    (date(2026, 5, 1), "International Labour Day"), (date(2026, 5, 5), "Patriots' Victory Day"),
    (date(2026, 5, 27), "Eid al-Adha (Arafa)"), (date(2026, 5, 28), "Downfall of the Derg"),
    (date(2026, 8, 26), "Mawlid (Birth of the Prophet)"), (date(2026, 9, 11), "Ethiopian New Year (Enkutatash)"),
    (date(2026, 9, 27), "Finding of the True Cross (Meskel)"),
    (date(2027, 1, 7), "Ethiopian Christmas (Genna)"), (date(2027, 1, 19), "Epiphany (Timket)"),
    (date(2027, 3, 2), "Victory of Adwa"), (date(2027, 3, 10), "Eid al-Fitr"),
    (date(2027, 4, 30), "Ethiopian Good Friday (Siklet)"), (date(2027, 5, 1), "International Labour Day"),
    (date(2027, 5, 2), "Ethiopian Easter (Fasika)"), (date(2027, 5, 5), "Patriots' Victory Day"),
    (date(2027, 5, 17), "Eid al-Adha (Arafa)"), (date(2027, 5, 28), "Downfall of the Derg"),
    (date(2027, 9, 12), "Ethiopian New Year (Enkutatash)"), (date(2027, 9, 28), "Finding of the True Cross (Meskel)"),
]:
    if not Holiday.search_count([("date", "=", day), ("company_id", "=", company.id)]):
        Holiday.create({"name": name, "date": day, "company_id": company.id,
                        "note": "Islamic holidays follow the moon; confirm the date when announced." if "Eid" in name or "Mawlid" in name else False})
log("holidays done")

# ---------------------------------------------------------------------------- allowances
CT = {code: env["ddfsc.payroll.component.type"].search([("code", "=", code), ("company_id", "=", company.id)], limit=1)
      for code in ("TAX_ALLOW", "PEN_ALLOW", "NONTAX_ALLOW", "SHIFT_DIFF", "OTHER_DED")}
Policy = env["ddfsc.allowance.policy"]
managers = [emp[k] for k in ("gm", "fm", "hrm", "proc", "sm", "opm", "mh", "qch", "store")]
supervisors = [emp[k] for k in ("mills", "pastas", "breads", "bisc", "ts", "pacc")]
p_transport = Policy.create({"name": "Transport Allowance", "code": "TRANSPORT", "component_type_id": CT["NONTAX_ALLOW"].id,
                             "calculation_method": "fixed", "fixed_amount": 1200, "eligibility_scope": "all",
                             "date_from": date(2026, 1, 1), "note": "Tax-exempt within the limit set under Payroll configuration."})
p_housing = Policy.create({"name": "Housing Allowance (Managers)", "code": "HOUSING", "component_type_id": CT["TAX_ALLOW"].id,
                           "calculation_method": "percentage_basic", "percentage": 15, "maximum_amount": 10000,
                           "eligibility_scope": "employee", "employee_ids": [(6, 0, [e.id for e in managers])],
                           "date_from": date(2026, 1, 1), "note": "15% of basic salary, at most ETB 10,000."})
p_resp = Policy.create({"name": "Responsibility Allowance", "code": "RESPONSIBILITY", "component_type_id": CT["PEN_ALLOW"].id,
                        "calculation_method": "fixed", "fixed_amount": 2500, "eligibility_scope": "employee",
                        "employee_ids": [(6, 0, [e.id for e in supervisors])], "date_from": date(2026, 1, 1)})
p_shift = Policy.create({"name": "Production Shift Allowance", "code": "SHIFT_PROD", "component_type_id": CT["SHIFT_DIFF"].id,
                         "calculation_method": "fixed", "fixed_amount": 800, "eligibility_scope": "department",
                         "department_ids": [(6, 0, [d.id for d in PRODUCTION])], "date_from": date(2026, 1, 1)})
p_bonus = Policy.create({"name": "Performance Bonus (one-time)", "code": "PERF_BONUS", "component_type_id": CT["TAX_ALLOW"].id,
                         "calculation_method": "fixed", "fixed_amount": 3000, "recurrence": "one_off",
                         "eligibility_scope": "all", "date_from": date(2026, 1, 1)})
Allowance = env["ddfsc.employee.allowance"]


def allowance(employee, policy, start, approve=True, note=None):
    record = Allowance.create({"employee_id": employee.id, "policy_id": policy.id, "date_from": start,
                               "amount": policy.calculate_amount(employee), "note": note or "Per HR policy 2026."})
    record.action_submit()
    if approve:
        record.action_manager_approve(); record.action_hr_approve(); record.action_finance_approve()
    return record


for key, employee in emp.items():
    if employee.version_id.contract_date_start <= date(2026, 10, 31) or key == "baker2":
        allowance(employee, p_transport, max(date(2026, 1, 1), employee.version_id.contract_date_start))
for employee in managers:
    allowance(employee, p_housing, date(2026, 1, 1))
for employee in supervisors:
    allowance(employee, p_resp, date(2026, 1, 1))
for employee in emp.values():
    if employee.department_id in PRODUCTION:
        allowance(employee, p_shift, max(date(2026, 1, 1), employee.version_id.contract_date_start))
allowance(emp["pop1"], p_bonus, date(2026, 11, 1), note="Best operator of Q3: zero rework on the long-pasta line.")
allowance(emp["qca"], p_bonus, date(2026, 11, 1), note="Led the ISO 22000 surveillance audit preparation.")
allowance(emp["bop"], p_bonus, date(2026, 11, 1), approve=False, note="Proposed by the biscuit supervisor (waiting approval).")
deduction = env["ddfsc.employee.payroll.component"].create({
    "employee_id": emp["grd2"].id, "component_type_id": CT["OTHER_DED"].id, "amount": 450, "recurrence": "one_off",
    "date_from": date(2026, 11, 1), "date_to": date(2026, 11, 30), "company_id": company.id,
    "note": "Replacement of lost uniform and safety boots (signed acknowledgement HR/2026/117)."})
deduction.action_approve()
log("allowances", Allowance.search_count([]))

# ---------------------------------------------------------------------------- promotion & salary revision
Change = env["ddfsc.employee.change.request"]
promo = Change.create({"request_type": "promotion", "reason_type": "performance", "employee_id": emp["pastas"].id,
                       "effective_date": date(2026, 11, 1), "proposed_grade_id": grade["G7"].id,
                       "proposed_basic_salary": 29000, "company_id": company.id,
                       "justification": "Raised pasta line efficiency from 78% to 91% and trained four new operators."})
promo.action_submit(); promo.action_manager_approve(); promo.action_hr_approve(); promo.action_gm_approve()
if promo.state != "applied":
    promo.action_apply()
pending = Change.create({"request_type": "salary_revision", "reason_type": "qualification", "employee_id": emp["lab"].id,
                         "effective_date": date(2027, 1, 1), "proposed_basic_salary": 14000, "company_id": company.id,
                         "justification": "Completed BSc in Food Science (Haramaya University)."})
pending.action_submit()
log("promotion", promo.state, "pending revision", pending.state)

# ---------------------------------------------------------------------------- time off
LeaveType = env["hr.leave.type"]
annual = LeaveType.browse(74)
sick = LeaveType.browse(75)
maternity = LeaveType.browse(78)
marriage = LeaveType.browse(80)
bereavement = LeaveType.browse(81)
unpaid = LeaveType.browse(82)
paternity = LeaveType.browse(79)
Allocation = env["hr.leave.allocation"].with_context(leave_skip_state_check=True)
for key, employee in emp.items():
    years = max(0, 2026 - employee.version_id.contract_date_start.year)
    days = 16 + years // 2  # Proclamation 1156/2019 Art. 77: 16 days + 1 day per 2 years of service
    allocation = Allocation.create({"name": "Annual leave 2026", "holiday_status_id": annual.id, "employee_id": employee.id,
                                    "number_of_days": days, "allocation_type": "regular", "date_from": date(2026, 1, 1),
                                    "date_to": date(2027, 12, 31)})
    if allocation.state != "validate":
        allocation.action_approve()
Leave = env["hr.leave"].with_context(leave_skip_state_check=True, mail_create_nolog=True)


def leave(key, leave_type, start, end, reason, approve=True):
    record = Leave.create({"name": reason, "employee_id": emp[key].id, "holiday_status_id": leave_type.id,
                           "request_date_from": start, "request_date_to": end})
    if approve:
        record.action_approve()
        if record.state != "validate" and hasattr(record, "action_validate"):
            record.action_validate()
    return record


leave("miller", annual, date(2026, 10, 12), date(2026, 10, 16), "Family visit in Harar")
leave("acc", sick, date(2026, 10, 20), date(2026, 10, 21), "Malaria treatment, medical certificate from Dil Chora Hospital")
leave("ppack", unpaid, date(2026, 10, 26), date(2026, 10, 28), "Personal matter (unpaid, approved by supervisor)")
leave("bpack", maternity, date(2026, 11, 2), date(2027, 3, 1), "Maternity leave (120 days)")
leave("elec", marriage, date(2026, 11, 9), date(2026, 11, 11), "Wedding")
leave("drv1", bereavement, date(2026, 11, 16), date(2026, 11, 18), "Death of father")
leave("rep", annual, date(2026, 11, 23), date(2026, 11, 27), "Annual leave")
leave("oven", paternity, date(2026, 11, 4), date(2026, 11, 6), "Birth of a son")
leave("so", annual, date(2026, 12, 21), date(2026, 12, 31), "Christmas holidays in Addis Ababa", approve=False)
leave("keeper", unpaid, date(2026, 12, 7), date(2026, 12, 8), "Court appearance", approve=False)
log("leaves", Leave.search_count([("employee_id", "in", [e.id for e in emp.values()])]))

# ---------------------------------------------------------------------------- attendance & overtime
env["ddfsc.overtime.policy"].create({
    "name": "DFC Overtime Policy 2026", "company_id": company.id, "date_from": date(2026, 1, 1), "minimum_minutes": 30,
    "include_non_working_days": True,
    "note": "Overtime must be ordered by the shift supervisor. Rates (Art. 68): day 1.5x, night 1.75x, "
            "weekly rest day 2x, public holiday 2.5x."})
Attendance = env["hr.attendance"]
OT_DAYS = [  # (employee, day, local check-in, local check-out)
    ("pop1", date(2026, 10, 7), (6, 0), (18, 0)),     # 4h after shift: day overtime
    ("pop2", date(2026, 10, 7), (6, 0), (23, 0)),     # runs into the night
    ("oven", date(2026, 10, 14), (5, 55), (19, 30)),
    ("mech", date(2026, 10, 18), (8, 30), (16, 30)),  # Sunday breakdown: rest-day overtime
    ("elec", date(2026, 10, 18), (9, 0), (15, 0)),
    ("miller", date(2026, 11, 3), (6, 0), (17, 0)),
    ("baker1", date(2026, 11, 10), (6, 0), (16, 30)),
]
for key, day, check_in, check_out in OT_DAYS:
    Attendance.create({"employee_id": emp[key].id, "check_in": utc(day, *check_in), "check_out": utc(day, *check_out)})
Overtime = env["ddfsc.overtime.request"]
for day in sorted({row[1] for row in OT_DAYS}):
    before = set(Overtime.search([]).ids)
    candidates = Overtime.generate_candidates(day)
    others = candidates.filtered(lambda request: request.employee_id not in Employee.browse([e.id for e in emp.values()]))
    others.filtered(lambda request: request.id not in before).unlink()
    for request in candidates - others:
        request.action_submit()
        if request.employee_id in (emp["elec"],):
            request.write({"approved_hours": max(request.approved_hours - 1, 0.5),
                           "review_note": "One hour was a break; approved 1h less."})
        if request.work_date.month == 10 or request.employee_id == emp["miller"]:
            request.action_approve()
log("overtime", [(r.employee_id.name, str(r.work_date), r.eligible_hours, r.state) for r in Overtime.search([])])

# ---------------------------------------------------------------------------- training
Course = env["ddfsc.training.course"]
courses = {}
for key, name, category, provider, hours, text in [
    ("gmp", "GMP & Food Hygiene", "Food Safety", "Ethiopian Food and Drug Authority (EFDA)", 8,
     "Personal hygiene, cleaning and sanitation, pest control, allergen handling."),
    ("haccp", "HACCP Level 2", "Food Safety", "Ethiopian Conformity Assessment Enterprise (ECAE)", 16,
     "Hazard analysis, critical control points, monitoring and corrective actions."),
    ("iso", "ISO 22000:2018 Internal Auditor", "Food Safety", "Ethiopian Standards Agency", 24,
     "Planning and running internal audits of the food-safety management system."),
    ("fire", "Fire Safety & Extinguisher Use", "Health & Safety", "Dire Dawa Fire & Emergency Service", 4,
     "Fire classes, extinguisher types, evacuation drill."),
    ("forklift", "Forklift Safe Operation", "Health & Safety", "Ethiopian Technical & Vocational Institute", 12,
     "Pre-use checks, load handling, pedestrian safety in the warehouse."),
    ("firstaid", "First Aid at Work", "Health & Safety", "Ethiopian Red Cross Society", 8,
     "CPR, burns, cuts and crush injuries common in mills and bakeries."),
    ("lead", "Supervisory Leadership", "Management", "Ethiopian Management Institute", 16,
     "Shift planning, coaching, handling conflict, Labour Proclamation basics for supervisors."),
    ("excel", "Excel for Payroll & Finance", "Finance", "Internal (Finance department)", 12,
     "Payroll reconciliation, pivot tables, PAYE and pension checks."),
]:
    courses[key] = Course.create({"name": name, "category": category, "provider": provider, "duration_hours": hours,
                                  "description": text, "company_id": company.id})
Session = env["ddfsc.training.session"]
Attendee = env["ddfsc.training.attendee"]


def session(course, start, days, venue, trainer, cost, attendees, done):
    record = Session.create({"name": "%s – %s" % (courses[course].name, start.strftime("%b %Y")), "course_id": courses[course].id,
                             "date_start": utc(start, 8, 30), "date_end": utc(start + timedelta(days=days - 1), 17, 0),
                             "venue": venue, "trainer": trainer, "capacity": max(len(attendees), 1) + 5, "cost": cost,
                             "company_id": company.id})
    record.action_schedule()
    for key, score in attendees:
        Attendee.create({"session_id": record.id, "employee_id": emp[key].id,
                         "attendance_state": ("completed" if score >= 60 else "attended") if done else "enrolled",
                         "assessment_score": score if done else 0,
                         "certificate_reference": "CERT-%s-%s" % (course.upper(), emp[key].employee_number[-4:]) if done and score >= 60 else False,
                         "certificate_expiry": start + timedelta(days=730) if done and score >= 60 and course in ("gmp", "haccp", "firstaid", "forklift") else False})
    if done:
        record.action_complete()
    return record


session("gmp", date(2026, 3, 10), 1, "Training hall, Admin block", "Ato Mulugeta Assefa (EFDA)", 18000,
        [("pop1", 88), ("pop2", 74), ("ppack", 69), ("baker1", 81), ("bop", 92), ("oven", 77), ("bpack", 58), ("mpack", 71)], True)
session("haccp", date(2026, 6, 15), 2, "Training hall, Admin block", "W/ro Saba Tefera (ECAE)", 42000,
        [("qch", 95), ("qca", 90), ("lab", 84), ("pastas", 79), ("breads", 72), ("bisc", 81), ("mills", 76)], True)
session("fire", date(2026, 9, 3), 1, "Factory yard", "Dire Dawa Fire & Emergency Service", 6000,
        [("grd1", 85), ("grd2", 80), ("safety", 96), ("keeper", 74), ("mech", 82), ("elec", 87), ("drv1", 70)], True)
session("firstaid", date(2026, 10, 22), 1, "Clinic room", "Ethiopian Red Cross Society, Dire Dawa branch", 9500,
        [("safety", 93), ("hro", 81), ("miller", 66), ("oven", 55), ("baker1", 78)], True)
session("lead", date(2026, 12, 8), 2, "Ras Hotel, Dire Dawa", "Ethiopian Management Institute", 65000,
        [("mills", 0), ("pastas", 0), ("breads", 0), ("bisc", 0), ("ts", 0)], False)
session("forklift", date(2026, 12, 15), 2, "Finished-goods warehouse", "Ethiopian Technical & Vocational Institute", 24000,
        [("keeper", 0), ("milla", 0), ("drv2", 0)], False)
Request = env["ddfsc.training.request"]
for key, course, state, why in [
    ("acc", "excel", "approved", "Month-end payroll reconciliation takes three days; needs pivot tables."),
    ("lab", "iso", "hr", "QC needs a second internal auditor before the ISO surveillance audit."),
    ("elec", "firstaid", "manager", "Works alone on night call-outs."),
    ("cash", "excel", "draft", "Cash reconciliation and bank statement matching."),
    ("rep", "lead", "rejected", "Wants to become a sales supervisor."),
]:
    request = Request.create({"employee_id": emp[key].id, "course_id": courses[course].id, "justification": why,
                              "expected_outcome": "Apply the skills on the job within one month."})
    if state != "draft":
        request.action_submit()
    if state in ("hr", "approved"):
        request.action_manager_approve()
    if state == "approved":
        request.action_hr_approve()
    if state == "rejected":
        request.action_reject()
log("training", Session.search_count([]), "sessions,", Request.search_count([]), "requests")

# ---------------------------------------------------------------------------- performance
Template = env["ddfsc.performance.template"]
t_operator = Template.create({"name": "Production Operator", "company_id": company.id, "line_ids": [
    (0, 0, {"name": "Output vs. shift target", "weight": 30, "target": "≥ 95% of planned tonnes/cartons"}),
    (0, 0, {"name": "Quality – rework & rejects", "weight": 25, "target": "Rejects ≤ 2%"}),
    (0, 0, {"name": "GMP & hygiene compliance", "weight": 20, "target": "No major GMP non-conformity"}),
    (0, 0, {"name": "Safety", "weight": 15, "target": "Zero lost-time incidents, PPE always worn"}),
    (0, 0, {"name": "Attendance & punctuality", "weight": 10, "target": "≤ 2 late arrivals per half-year"})]})
t_supervisor = Template.create({"name": "Supervisor / Section Head", "company_id": company.id, "line_ids": [
    (0, 0, {"name": "Line efficiency (OEE)", "weight": 30, "target": "≥ 85%"}),
    (0, 0, {"name": "Cost – waste & energy per tonne", "weight": 20, "target": "Within budget"}),
    (0, 0, {"name": "Team development", "weight": 20, "target": "Every operator trained on GMP"}),
    (0, 0, {"name": "Safety & food safety leadership", "weight": 20, "target": "All audits passed"}),
    (0, 0, {"name": "Reporting on time", "weight": 10, "target": "Shift report by 14:30"})]})
t_office = Template.create({"name": "Office & Support Staff", "company_id": company.id, "line_ids": [
    (0, 0, {"name": "Accuracy of work", "weight": 35, "target": "≤ 1 error per month"}),
    (0, 0, {"name": "Timeliness", "weight": 25, "target": "Deadlines met"}),
    (0, 0, {"name": "Customer & colleague service", "weight": 20, "target": "No justified complaints"}),
    (0, 0, {"name": "Initiative & improvement", "weight": 20, "target": "One improvement per half-year"})]})
Cycle = env["ddfsc.performance.cycle"]
h1 = Cycle.create({"name": "2026 First Half (Jan–Jun)", "date_start": date(2026, 1, 1), "date_end": date(2026, 6, 30), "company_id": company.id})
h2 = Cycle.create({"name": "2026 Second Half (Jul–Dec)", "date_start": date(2026, 7, 1), "date_end": date(2026, 12, 31), "company_id": company.id})
h1.action_open(); h2.action_open()
Evaluation = env["ddfsc.performance.evaluation"]


def template_for(employee):
    if employee.department_id in PRODUCTION and employee.version_id.wage < 20000:
        return t_operator
    if employee.version_id.wage >= 20000:
        return t_supervisor
    return t_office


def evaluate(employee, cycle, stage, base):
    record = Evaluation.create({"employee_id": employee.id, "cycle_id": cycle.id, "template_id": template_for(employee).id})
    if stage == "draft":
        return record
    record.action_start()
    for line in record.line_ids:
        line.write({"self_score": min(100, base + random.randint(-2, 10)),
                    "supervisor_score": min(100, max(0, base + random.randint(-8, 6)))})
    record.self_comment = "I met my main targets; I need more training on the new packing machine."
    if stage == "self_assessment":
        return record
    record.action_submit_self()
    record.supervisor_comment = random.choice([
        "Reliable and punctual. Keeps the work area clean.", "Good output but must improve record keeping.",
        "Excellent attitude; ready for more responsibility.", "Needs closer follow-up on GMP rules."])
    if stage == "supervisor_review":
        return record
    record.action_submit_supervisor()
    record.hr_comment = "Reviewed with HR; agreed development actions recorded."
    if stage == "hr_review":
        return record
    record.action_finalize()
    return record


stages = ["finalized"] * 3 + ["hr_review", "supervisor_review", "self_assessment", "draft"]
for index, (key, employee) in enumerate(emp.items()):
    if key in ("gm", "baker2"):
        continue
    base = random.choice([58, 66, 72, 78, 84, 91])
    evaluate(employee, h1, "finalized", base)
    evaluate(employee, h2, stages[index % len(stages)], base + random.randint(-5, 5))
h1.action_close()
Goal = env["ddfsc.performance.goal"]
for key, name, target, weight, progress, state in [
    ("pastas", "Raise long-pasta line OEE", "OEE from 82% to 88% by December", 40, 70, "agreed"),
    ("pastas", "Cut packaging film waste", "Film waste below 1.5%", 30, 45, "agreed"),
    ("mills", "Improve flour extraction rate", "Extraction 76% → 78% with same wheat blend", 50, 60, "agreed"),
    ("qch", "ISO 22000 surveillance audit", "Pass with zero major non-conformities", 50, 100, "completed"),
    ("pop1", "Become line-change certified", "Do 5 die changes alone under 25 minutes", 30, 80, "agreed"),
    ("buyer", "Second wheat supplier", "Qualify one more local wheat supplier in Arsi", 40, 20, "draft"),
    ("hro", "Digitise personnel files", "All 45 files scanned into Odoo", 30, 55, "agreed"),
]:
    goal = Goal.create({"employee_id": emp[key].id, "cycle_id": h2.id, "name": name, "target": target,
                        "weight": weight, "progress": progress})
    if state in ("agreed", "completed"):
        goal.action_agree()
    if state == "completed":
        goal.action_complete()
log("performance", Evaluation.search_count([]), "evaluations")

# ---------------------------------------------------------------------------- disciplinary
DType = env["ddfsc.disciplinary.type"]
dtypes = {name: DType.create({"name": name, "severity": severity}) for name, severity in [
    ("Late arrival (repeated)", "low"), ("Absence without notice", "medium"), ("GMP / hygiene violation", "medium"),
    ("Safety rule violation", "high"), ("Insubordination", "high"), ("Theft or fraud", "critical"),
    ("Sleeping on duty", "high")]}
Case = env["ddfsc.disciplinary.case"]
hr_user = users.get("hirut.hr", env.user)


def case(key, kind, day, reporter, text, stage, **extra):
    record = Case.create(dict({"employee_id": emp[key].id, "type_id": dtypes[kind].id, "incident_date": day,
                               "reported_by": reporter, "description": text, "investigator_id": hr_user.id}, **extra))
    for step, method in (("investigation", "action_start_investigation"), ("response", "action_request_response"),
                         ("hearing", "action_schedule_hearing"), ("approval", "action_submit_decision"),
                         ("closed", "action_close")):
        getattr(record, method)()
        if record.state == stage:
            break
    return record


case("milla", "Late arrival (repeated)", date(2026, 8, 21), "Kebede Mulugeta (Mill Shift Supervisor)",
     "Arrived 35–50 minutes late on 4 days in August (biometric records attached).", "closed",
     findings="Lateness confirmed by attendance records.", employee_response="Transport problem from Melka Jebdu.",
     action_type="warning", action_note="First written warning. Next lateness within 6 months leads to a final warning.")
case("ppack", "GMP / hygiene violation", date(2026, 10, 30), "Eden Tsegaye (QC)",
     "Entered the packing area without a hairnet and with a ring during the GMP walk-through.", "hearing",
     findings="Confirmed by QC photo and two witnesses.", employee_response="Forgot the hairnet in the locker.",
     hearing_date=utc(date(2026, 12, 2), 10, 0))
case("grd2", "Sleeping on duty", date(2026, 11, 14), "Fatuma Ali (Safety Officer)",
     "Found asleep at Gate 2 at 02:40 during the night shift.", "investigation")
case("drv2", "Absence without notice", date(2026, 11, 19), "Ibrahim Yusuf (Transport Supervisor)",
     "Did not report for the Dire Dawa–Adama delivery and could not be reached.", "response",
     findings="Absent 2 days; no leave request.")
case("bop", "Safety rule violation", date(2026, 5, 6), "Zewditu Haile (Biscuit Supervisor)",
     "Removed the guard of the cutting roller to clear a jam without lock-out.", "closed",
     findings="Confirmed; no injury.", employee_response="Accepts the mistake.", action_type="corrective",
     action_note="Re-training on lock-out/tag-out completed 20 May 2026.")
Case.create({"employee_id": emp["rep"].id, "type_id": dtypes["Insubordination"].id, "incident_date": date(2026, 11, 24),
             "reported_by": "Dawit Girma (Sales Manager)", "description": "Refused the assigned route to Jijiga."})
log("disciplinary", Case.search_count([]))

# ---------------------------------------------------------------------------- loans & advances configuration
LoanType = env["ddfsc.loan.type"]
bank_journal = env["account.journal"].search([("type", "=", "bank"), ("company_id", "=", company.id)], limit=1)
Account = env["account.account"]


def account(code, name, kind):
    found = Account.search([("code", "=", code)], limit=1)
    return found or Account.create({"code": code, "name": name, "account_type": kind})


acc_loans = account("128100", "Staff Loans Receivable", "asset_current")
acc_adv = account("128200", "Employee Purchase & Travel Advances", "asset_current")
acc_writeoff = account("643000", "Staff Receivables Written Off", "expense")
acc_supplies = account("611100", "Factory Spare Parts & Supplies", "expense")
acc_travel = account("613000", "Travel & Per Diem", "expense")
staff_loan = env.ref("ddfsc_payroll.loan_type_staff")
staff_loan.write({"name": "Staff Loan", "min_amount": 2000, "max_amount": 60000, "maximum_months_basic": 3,
                  "maximum_term_months": 12, "maximum_net_deduction_percent": 30, "min_installment_amount": 500,
                  "allow_custom_installments": True, "shortfall_policy": "next_installment",
                  "approval_route": "manager_hr_finance", "journal_id": bank_journal.id,
                  "receivable_account_id": acc_loans.id, "writeoff_account_id": acc_writeoff.id})
emergency = LoanType.create({"name": "Emergency Loan (medical / bereavement)", "code": "EMERGENCY",
                             "transaction_type": "employee_loan", "max_amount": 15000, "maximum_months_basic": 1,
                             "maximum_term_months": 6, "maximum_net_deduction_percent": 20,
                             "shortfall_policy": "new_installment", "approval_route": "hr_finance",
                             "journal_id": bank_journal.id, "receivable_account_id": acc_loans.id,
                             "writeoff_account_id": acc_writeoff.id})
purchase = env.ref("ddfsc_payroll.loan_type_purchase_advance")
purchase.write({"name": "Purchase Advance (local purchase)", "max_amount": 50000, "settlement_days": 7,
                "deadline_basis": "disbursement", "reminder_days_before": 2, "reminder_interval_days": 2,
                "escalation_user_id": users.get("yonas.finance", env.user).id, "overdue_policy": "block",
                "maximum_net_deduction_percent": 30, "approval_route": "hr_finance", "journal_id": bank_journal.id,
                "receivable_account_id": acc_adv.id, "expense_account_id": acc_supplies.id,
                "writeoff_account_id": acc_writeoff.id})
travel = LoanType.create({"name": "Travel / Per Diem Advance", "code": "TRAVEL_ADV", "transaction_type": "purchase_advance",
                          "max_amount": 20000, "maximum_months_basic": 0, "settlement_days": 5, "deadline_basis": "return",
                          "reminder_days_before": 1, "reminder_interval_days": 2, "overdue_policy": "notify",
                          "maximum_net_deduction_percent": 25, "approval_route": "finance",
                          "escalation_user_id": users.get("yonas.finance", env.user).id, "journal_id": bank_journal.id,
                          "receivable_account_id": acc_adv.id, "expense_account_id": acc_travel.id,
                          "writeoff_account_id": acc_writeoff.id})
company.ddfsc_exit_recovery_percent = 33.33
Loan = env["ddfsc.employee.loan"]


def new_loan(key, category, amount, purpose, requested, months=0, schedule=None, kind="employee_loan", **extra):
    vals = dict({"employee_id": emp[key].id, "transaction_type": kind, "loan_type_id": category.id, "amount": amount,
                 "purpose": purpose, "requested_date": requested, "term_months": months}, **extra)
    if schedule:
        vals["repayment_ids"] = [(0, 0, {"sequence": n, "due_date": due, "total_due": value})
                                 for n, (due, value) in enumerate(schedule, start=1)]
    return Loan.create(vals)


def approve(loan):
    loan.action_submit()
    if loan.state == "submitted":
        loan.action_manager_approve()
    if loan.state == "manager":
        loan.action_hr_approve()
    loan.action_finance_approve()
    return loan


def disburse(loan, day, ref):
    loan.write({"disbursement_date": day, "disbursement_reference": ref})
    loan.action_disburse()
    return loan


# Loans: repayments start with the October 2026 payroll.
disburse(approve(new_loan("pop1", staff_loan, 15000, "School fees and uniforms for three children.", date(2026, 9, 1),
                          schedule=[(date(2026, 10, 25), 2000), (date(2026, 11, 25), 2000), (date(2026, 12, 25), 3000),
                                    (date(2027, 1, 25), 3000), (date(2027, 2, 25), 2500), (date(2027, 3, 25), 2500)])),
         date(2026, 9, 5), "CBE TT 2609-0412")
l_kebede = new_loan("mills", staff_loan, 36000, "Roof replacement after the August floods in Sabian.", date(2026, 9, 1), months=12)
l_kebede.action_submit(); l_kebede.action_manager_approve(); l_kebede.action_hr_approve()
l_kebede.repayment_ids.unlink()
l_kebede.write({"repayment_ids": [(0, 0, {"sequence": n, "due_date": date(2026, 10, 25) + relativedelta(months=n - 1),
                                           "total_due": 3000}) for n in range(1, 13)]})
l_kebede.action_finance_approve()
disburse(l_kebede, date(2026, 9, 8), "CBE TT 2609-0466")
disburse(approve(new_loan("baker1", emergency, 8000, "Hospital bill for mother (Dil Chora Referral Hospital).",
                          date(2026, 9, 10), months=4)), date(2026, 9, 12), "CASH PV 0912")
disburse(approve(new_loan("drv2", staff_loan, 20000, "Down payment for a Bajaj three-wheeler for his brother.",
                          date(2026, 9, 1), months=10)), date(2026, 9, 6), "CBE TT 2609-0431")
l_liya = new_loan("acc", staff_loan, 12000, "Laptop for evening MBA studies (Dire Dawa University).", date(2026, 11, 10),
                  schedule=[(date(2026, 12, 25), 3000), (date(2027, 1, 25), 3000), (date(2027, 2, 25), 3000),
                            (date(2027, 3, 25), 3000)])
approve(l_liya)  # approved, waiting for Finance to pay it out
l_beth = new_loan("so", staff_loan, 18000, "Furniture after moving house.", date(2026, 11, 18), months=8)
l_beth.action_submit(); l_beth.action_manager_approve()  # waiting for HR
new_loan("pop2", staff_loan, 9000, "Wedding expenses (December).", date(2026, 11, 24), months=6)  # draft
l_biruk = new_loan("cash", staff_loan, 30000, "Car purchase.", date(2026, 10, 20), months=12)
l_biruk.action_submit(); l_biruk.action_manager_approve()
l_biruk.rejection_reason = "Above the 3-month salary limit for this category; resubmit up to ETB 36,000 is allowed only for G5+."
l_biruk.action_reject()

# Purchase / travel advances
a_rahel = approve(new_loan("buyer", purchase, 25000, "Spare parts for pasta extruder: bearings, die O-rings, heater bands.",
                           date(2026, 11, 17), kind="purchase_advance", purchase_date=date(2026, 11, 19)))
disburse(a_rahel, date(2026, 11, 18), "CASH PV 1118")
Expense = env["ddfsc.advance.expense"]


def evidence(label):
    return env["ir.attachment"].create({"name": "%s.txt" % label, "datas": __import__("base64").b64encode(
        ("Scanned receipt: %s" % label).encode())}).ids


r1 = Expense.create({"advance_id": a_rahel.id, "date": date(2026, 11, 19), "vendor": "Abdi Bearings & Spares, Kezira",
                     "receipt_number": "FS 004512", "description": "SKF bearings 6208 x 6, O-ring kit", "amount": 12400,
                     "attachment_ids": [(6, 0, evidence("FS004512"))]})
r1.action_submit(); r1.action_approve()
r2 = Expense.create({"advance_id": a_rahel.id, "date": date(2026, 11, 20), "vendor": "Dire Electrical Trading",
                     "receipt_number": "FS 118734", "description": "Heater bands 220V x 4", "amount": 8750,
                     "attachment_ids": [(6, 0, evidence("FS118734"))]})
r2.action_submit()  # waiting for Finance review
a_getnet = approve(new_loan("proc", purchase, 40000, "Emergency purchase of sieving cloth for the mill.",
                            date(2026, 10, 19), kind="purchase_advance"))
disburse(a_getnet, date(2026, 10, 20), "CBE TT 2610-0877")
r3 = Expense.create({"advance_id": a_getnet.id, "date": date(2026, 10, 22), "vendor": "Bole Mill Supplies PLC, Addis Ababa",
                     "receipt_number": "FS 220981", "description": "Nylon sieving cloth 60 m", "amount": 31500,
                     "attachment_ids": [(6, 0, evidence("FS220981"))]})
r3.action_submit(); r3.action_approve()  # 8,500 still open, deadline passed -> overdue
a_ibrahim = approve(new_loan("ts", travel, 6000, "Per diem and fuel: delivery trip to Jijiga and Harar.", date(2026, 11, 9),
                             kind="purchase_advance", return_date=date(2026, 11, 14)))
disburse(a_ibrahim, date(2026, 11, 10), "CASH PV 1110")
r4 = Expense.create({"advance_id": a_ibrahim.id, "date": date(2026, 11, 14), "vendor": "Per diem 3 days + fuel receipts",
                     "receipt_number": "TR-1114", "description": "Per diem 3 x 1,000 and fuel 1,200", "amount": 4200,
                     "attachment_ids": [(6, 0, evidence("TR1114"))]})
r4.action_submit(); r4.action_approve()
s_return = env["ddfsc.loan.settlement"].create({"loan_id": a_ibrahim.id, "settlement_type": "cash_return", "amount": 1800,
                                                 "date": date(2026, 11, 15), "reference": "Cash receipt CR-0455"})
s_return.action_submit(); s_return.action_approve()  # settled
a_mohammed = approve(new_loan("drv1", travel, 3500, "Per diem: Adama delivery.", date(2026, 10, 27),
                              kind="purchase_advance", return_date=date(2026, 10, 30)))
disburse(a_mohammed, date(2026, 10, 28), "CASH PV 1028")
s_payroll = env["ddfsc.loan.settlement"].create({
    "loan_id": a_mohammed.id, "settlement_type": "payroll_recovery", "amount": 3500, "date": date(2026, 11, 6),
    "recovery_start_date": date(2026, 11, 25), "recovery_months": 2,
    "reason": "No receipts submitted; employee agreed to payroll recovery (signed form FIN-07)."})
s_payroll.action_submit(); s_payroll.action_approve()
a_senait = approve(new_loan("keeper", purchase, 5000, "Cleaning chemicals and pallets wrap.", date(2026, 11, 20),
                            kind="purchase_advance"))
disburse(a_senait, date(2026, 11, 21), "CASH PV 1121")
extension = env["ddfsc.loan.deadline.extension"].create({
    "loan_id": a_senait.id, "new_deadline": date(2026, 12, 5),
    "reason": "Supplier in Addis delivers the stretch film on 2 December."})
extension.action_approve()
env["ddfsc.employee.loan"]._cron_overdue_and_reminders()
log("loans", [(l.name, l.employee_id.name, l.state, l.outstanding_balance) for l in Loan.search([])])

# ---------------------------------------------------------------------------- payroll accounting
Account = env["account.account"]


def gl(code, name, kind):
    return Account.search([("code", "=", code)], limit=1) or Account.create(
        {"code": code, "name": name, "account_type": kind})


salary_journal = env["account.journal"].search([("code", "=", "SAL"), ("company_id", "=", company.id)], limit=1) \
    or env["account.journal"].create({"name": "Salaries", "code": "SAL", "type": "general", "company_id": company.id})
env["res.config.settings"].create({
    "ddfsc_payroll_journal_id": salary_journal.id,
    "ddfsc_salary_expense_account_id": gl("630000", "Salary Expenses", "expense").id,
    "ddfsc_employer_pension_expense_account_id": gl("631000", "Employer Pension Contribution (11%)", "expense").id,
    "ddfsc_salary_payable_account_id": gl("230000", "Salary Payable", "liability_current").id,
    "ddfsc_income_tax_payable_account_id": gl("231100", "Employment Income Tax Payable (PAYE)", "liability_current").id,
    "ddfsc_pension_payable_account_id": gl("231200", "Pension Contribution Payable (POESSA)", "liability_current").id,
    "ddfsc_other_deduction_account_id": gl("630000", "Salary Expenses", "expense").id,
}).execute()
log("payroll accounting", salary_journal.name)

# ---------------------------------------------------------------------------- payroll runs
Run = env["hr.payslip.run"]


def payroll_run(name, start, end):
    run = Run.create(keep("hr.payslip.run", {"name": name, "date_start": start, "date_end": end,
                                              "struct_id": structure.id, "company_id": company.id}))
    employees = Employee.search([("id", "in", [e.id for e in emp.values()])])
    env["hr.payslip.employees"].with_context(active_id=run.id).create(
        {"employee_ids": [(6, 0, employees.ids)]}).compute_sheet()
    return run


october = payroll_run("Salary October 2026 (Tikimt 2019 E.C.)", date(2026, 10, 1), date(2026, 10, 31))
for slip in october.slip_ids:
    slip.action_payslip_done()
for method in ("action_validate_batch", "action_approve_batch", "close_payslip_run"):
    try:
        getattr(october, method)()
    except Exception as error:  # batch controls may need extra steps; the payslips are done
        log("october batch", method, "skipped:", error)
log("october", len(october.slip_ids), "payslips", set(october.slip_ids.mapped("state")),
    "net total", round(sum(s.ddfsc_net_pay for s in october.slip_ids), 2))

# Tamrat (driver) leaves at the end of November with an open loan.
emp["drv2"].departure_date = date(2026, 11, 30)
if "departure_description" in Employee._fields:
    emp["drv2"].departure_description = "Resigned to start his own transport business."
env["ddfsc.loan.exit.settlement"].create({"employee_id": emp["drv2"].id, "departure_date": date(2026, 11, 30),
                                          "method": "both", "note": "Final pay: November salary + leave payout."})

november = payroll_run("Salary November 2026 (Hidar 2019 E.C.)", date(2026, 11, 1), date(2026, 11, 30))
log("november", len(november.slip_ids), "payslips computed, left for you to confirm",
    "net total", round(sum(s.ddfsc_net_pay for s in november.slip_ids), 2))
env.cr.commit()
log("DONE")
