import frappe
from frappe import _
from frappe.model.document import Document


class EmployeeSalaryAccountingTemplate(Document):
	def validate(self):
		self.validate_employees()
		seen = set()
		for r in self.details:
			if r.salary_slip_field in seen:
				frappe.throw(_("Row {0}: {1} is mapped twice. A duplicate would make the posting ambiguous.").format(r.idx, frappe.bold(r.salary_slip_field)))
			seen.add(r.salary_slip_field)

			source = frappe.db.get_value("Salary Slip Field Master", r.salary_slip_field, "source_type")
			if source == "Earning Component" and r.account_type != "Earning" or source == "Deduction Component" and r.account_type != "Deduction":
				frappe.throw(_("Row {0}: {1} is a {2}, so Account Type must match").format(r.idx, r.salary_slip_field, source))
			if r.debit_account == r.credit_account:
				frappe.throw(_("Row {0}: Debit and Credit Account cannot be the same").format(r.idx))
			if r.cost_center and frappe.db.get_value("Cost Center", r.cost_center, "company") != self.company:
				frappe.throw(_("Row {0}: Cost Center {1} does not belong to {2}").format(r.idx, r.cost_center, self.company))
			for f in ("debit_account", "credit_account"):
				a = frappe.db.get_value("Account", r.get(f), ["company", "is_group", "disabled", "account_type"], as_dict=True)
				if a.company != self.company:
					frappe.throw(_("Row {0}: {1} does not belong to {2}").format(r.idx, r.get(f), self.company))
				if a.is_group or a.disabled:
					frappe.throw(_("Row {0}: {1} must be an enabled, non-group account").format(r.idx, r.get(f)))
				if a.account_type and a.account_type not in ("Payable", "Receivable", "Equity"):
					# the Journal Entry puts the Employee as party on every row, and ERPNext only allows that on these
					frappe.throw(
						_("Row {0}: {1} has Account Type {2}. To keep an employee-wise ledger the account must have Account Type Payable, Receivable, Equity or none.").format(
							r.idx, r.get(f), a.account_type
						)
					)

	def validate_employees(self):
		seen = set()
		for r in self.employees:
			if r.employee in seen:
				frappe.throw(_("Row {0}: Employee {1} is added twice").format(r.idx, frappe.bold(r.employee)))
			seen.add(r.employee)
			company = frappe.db.get_value("Employee", r.employee, "company")
			if company != self.company:
				frappe.throw(_("Row {0}: Employee {1} belongs to {2}, not {3}").format(r.idx, frappe.bold(r.employee), company, self.company))
			if self.is_active:
				other = frappe.db.sql(
					"""select t.name from `tabEmployee Salary Accounting Template` t
					join `tabSalary Accounting Employee` e on e.parent = t.name
					where e.employee = %s and t.is_active = 1 and t.name != %s limit 1""",
					(r.employee, self.name),
				)
				if other:
					frappe.throw(_("Row {0}: Employee {1} is already assigned to template {2}").format(r.idx, frappe.bold(r.employee), frappe.bold(other[0][0])))

	def on_update(self):
		"""Mirror the assignment on the Employee (read-only field) so it is visible there."""
		mine = {r.employee for r in self.employees} if self.is_active else set()
		for emp in frappe.get_all("Employee", filters={"custom_salary_accounting_template": self.name}, pluck="name"):
			if emp not in mine:
				frappe.db.set_value("Employee", emp, "custom_salary_accounting_template", None, update_modified=False)
		for emp in mine:
			frappe.db.set_value("Employee", emp, "custom_salary_accounting_template", self.name, update_modified=False)

	def on_trash(self):
		for emp in frappe.get_all("Employee", filters={"custom_salary_accounting_template": self.name}, pluck="name"):
			frappe.db.set_value("Employee", emp, "custom_salary_accounting_template", None, update_modified=False)
