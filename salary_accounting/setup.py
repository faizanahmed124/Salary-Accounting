import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

MASTER = "Salary Slip Field Master"

# Standard Salary Slip totals offered in the field selector. Custom Currency / Float fields are added automatically.
PARENT_FIELDS = ["gross_pay", "net_pay", "total_deduction", "total_earnings"]


def after_install():
	setup()


def after_migrate():
	setup()


def setup():
	create_custom_fields(
		{
			"Employee": [
				{
					"fieldname": "custom_salary_accounting_template",
					"label": "Salary Accounting Template",
					"fieldtype": "Link",
					"options": "Employee Salary Accounting Template",
					"insert_after": "payroll_cost_center",
					"read_only": 1,
					"no_copy": 1,
					"description": "Set from the template's Employees table",
				}
			],
			"Salary Slip": [
				{
					"fieldname": "custom_salary_journal_entry",
					"label": "Salary Journal Entry",
					"fieldtype": "Link",
					"options": "Journal Entry",
					"read_only": 1,
					"no_copy": 1,
					"print_hide": 1,
					"insert_after": "company",
				}
			],
			"Journal Entry": [
				{
					"fieldname": "custom_salary_slip",
					"label": "Salary Slip",
					"fieldtype": "Link",
					"options": "Salary Slip",
					"read_only": 1,
					"no_copy": 1,
					"insert_after": "voucher_type",
				}
			],
		}
	)
	for dt in ("Employee", "Salary Slip", "Journal Entry"):
		frappe.clear_cache(doctype=dt)
		frappe.db.updatedb(dt)  # make sure the columns exist even if the Custom Field row was already there
	sync_field_master()


def _add(label, **vals):
	if frappe.db.exists(MASTER, label):
		return
	frappe.get_doc({"doctype": MASTER, "label": label, **vals}).insert(ignore_permissions=True)


def sync_field_master():
	"""Create the approved selector values that are missing. Existing ones are never touched."""
	meta = frappe.get_meta("Salary Slip")
	for df in meta.fields:
		if df.fieldtype in ("Currency", "Float") and (df.fieldname in PARENT_FIELDS or df.fieldname.startswith("custom_")):
			_add(df.label or df.fieldname, source_type="Parent Field", slip_field=df.fieldname)
	for c in frappe.get_all("Salary Component", fields=["name", "type"]):
		add_component(c.name, c.type)


def add_component(name, type_):
	kind = "Earning" if type_ == "Earning" else "Deduction"
	_add(f"{name} ({kind})", source_type=f"{kind} Component", salary_component=name)


def on_salary_component_insert(doc, method=None):
	add_component(doc.name, doc.type)


def on_custom_field_insert(doc, method=None):
	"""A new custom Currency / Float field on Salary Slip becomes selectable straight away."""
	if doc.dt == "Salary Slip" and doc.fieldtype in ("Currency", "Float"):
		_add(doc.label or doc.fieldname, source_type="Parent Field", slip_field=doc.fieldname)
