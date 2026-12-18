import frappe
from frappe import _
from frappe.utils import flt


def get_template(slip):
	name = frappe.db.sql(
		"""select t.name from `tabEmployee Salary Accounting Template` t
		join `tabSalary Accounting Employee` e on e.parent = t.name
		where e.employee = %s and t.is_active = 1 and t.company = %s limit 1""",
		(slip.employee, slip.company),
	)
	name = name[0][0] if name else None
	if not name:
		frappe.throw(
			_("Employee {0} is not assigned to any active Salary Accounting Template for {1}. Add the employee in a template's Employees table."
			).format(frappe.bold(slip.employee), slip.company)
		)
	t = frappe.get_doc("Employee Salary Accounting Template", name)
	if not t.is_active:
		frappe.throw(_("Salary Accounting Template {0} is not active").format(frappe.bold(name)))
	if t.company != slip.company:
		frappe.throw(
			_("Salary Accounting Template {0} belongs to {1}, but the Salary Slip is for {2}").format(
				frappe.bold(name), t.company, slip.company
			)
		)
	return t


def slip_value(slip, field):
	"""The amount already on the slip for one selector value. Nothing is calculated."""
	if field.source_type == "Parent Field":
		return flt(slip.get(field.slip_field))
	table = "earnings" if field.source_type == "Earning Component" else "deductions"
	return sum(flt(r.amount) for r in slip.get(table) if r.salary_component == field.salary_component)


def build_lines(slip, template):
	"""Journal Entry account rows for the slip, plus the template rows that were skipped as zero."""
	precision = frappe.get_precision("Journal Entry Account", "debit_in_account_currency")
	cc_default = frappe.db.get_value("Employee", slip.employee, "payroll_cost_center") or frappe.get_cached_value(
		"Company", slip.company, "cost_center"
	)
	acc_cache = {}

	def account(name):
		if name not in acc_cache:
			acc_cache[name] = frappe.get_cached_value(
				"Account", name, ["account_type", "report_type", "company", "is_group", "disabled"], as_dict=True
			)
		return acc_cache[name]

	totals = {}  # (account, cost_center) -> [debit, credit]

	def put(acc, cost_center, debit, credit):
		a = account(acc)
		cc = cost_center if a.report_type == "Profit and Loss" else None
		cell = totals.setdefault((acc, cc), [0, 0])
		cell[0] += debit
		cell[1] += credit

	for row in template.details:
		if not row.is_active:
			continue
		amount = slip_value(slip, frappe.get_cached_doc("Salary Slip Field Master", row.salary_slip_field))
		if not flt(amount, precision):
			continue  # blank / zero: skipped
		debit_acc, credit_acc = row.debit_account, row.credit_account
		if amount < 0:  # a negative value reverses the direction
			debit_acc, credit_acc, amount = credit_acc, debit_acc, -amount
		cc = row.cost_center or cc_default
		put(debit_acc, cc, amount, 0)
		put(credit_acc, cc, 0, amount)

	lines = []
	for (acc, cc), (dr, cr) in totals.items():
		net = flt(dr - cr, precision)
		if not net:
			continue
		line = {
			"account": acc,
			"cost_center": cc,
			"debit_in_account_currency": net if net > 0 else 0,
			"credit_in_account_currency": -net if net < 0 else 0,
			"party_type": "Employee",  # every row carries the employee, so each account has an employee-wise ledger
			"party": slip.employee,
		}
		lines.append(line)

	diff = flt(sum(l["debit_in_account_currency"] - l["credit_in_account_currency"] for l in lines), precision)
	if diff:
		frappe.throw(_("Journal Entry for Salary Slip {0} does not balance (difference {1})").format(slip.name, diff))
	return lines


def before_submit(slip, method=None):
	"""Stop the submit early with a clear message, before anything else is posted."""
	t = get_template(slip)
	build_lines(slip, t)


def on_submit(slip, method=None):
	existing = frappe.db.get_value("Salary Slip", slip.name, "custom_salary_journal_entry")
	if existing and frappe.db.get_value("Journal Entry", existing, "docstatus") == 1:
		return  # already posted: never post twice on a retry
	lines = build_lines(slip, get_template(slip))
	if not lines:
		frappe.msgprint(_("All mapped values are zero: no Journal Entry created"), alert=True)
		return
	je = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"voucher_type": "Journal Entry",
			"company": slip.company,
			"posting_date": slip.posting_date,
			"custom_salary_slip": slip.name,
			"user_remark": _("Salary Slip {0} - {1} ({2} to {3})").format(
				slip.name, slip.employee_name or slip.employee, slip.start_date, slip.end_date
			),
			"accounts": lines,
		}
	)
	je.flags.ignore_permissions = True
	je.insert()
	je.submit()
	frappe.db.set_value("Salary Slip", slip.name, "custom_salary_journal_entry", je.name, update_modified=False)
	slip.custom_salary_journal_entry = je.name
	frappe.msgprint(_("Journal Entry {0} created").format(frappe.utils.get_link_to_form("Journal Entry", je.name)), alert=True)


def on_cancel(slip, method=None):
	je = frappe.db.get_value("Salary Slip", slip.name, "custom_salary_journal_entry")
	if not je or frappe.db.get_value("Journal Entry", je, "docstatus") != 1:
		return
	doc = frappe.get_doc("Journal Entry", je)
	doc.flags.ignore_permissions = True
	doc.cancel()
