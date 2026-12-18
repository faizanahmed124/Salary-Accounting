import frappe


def execute():
	"""Employees that already had a template on their Employee record become rows in that template."""
	frappe.reload_doc("salary_accounting", "doctype", "salary_accounting_employee")
	frappe.reload_doc("salary_accounting", "doctype", "employee_salary_accounting_template")
	rows = frappe.get_all(
		"Employee",
		filters={"custom_salary_accounting_template": ["is", "set"]},
		fields=["name", "custom_salary_accounting_template as tpl"],
	)
	for r in rows:
		t = frappe.get_doc("Employee Salary Accounting Template", r.tpl)
		if not any(e.employee == r.name for e in t.employees):
			t.append("employees", {"employee": r.name})
			t.flags.ignore_validate = True
			t.save(ignore_permissions=True)
