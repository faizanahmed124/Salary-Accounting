import frappe
from frappe import _
from frappe.model.document import Document


class SalarySlipFieldMaster(Document):
	def validate(self):
		if self.source_type == "Parent Field":
			self.salary_component = None
			df = frappe.get_meta("Salary Slip").get_field(self.slip_field or "")
			if not df or df.fieldtype not in ("Currency", "Float"):
				frappe.throw(_("{0} is not a Currency or Float field of Salary Slip").format(frappe.bold(self.slip_field)))
		else:
			self.slip_field = None
			if not self.salary_component:
				frappe.throw(_("Salary Component is required"))
			kind = "Earning" if self.source_type == "Earning Component" else "Deduction"
			if frappe.db.get_value("Salary Component", self.salary_component, "type") != kind:
				frappe.throw(_("{0} is not an {1} component").format(frappe.bold(self.salary_component), kind))
		dup = frappe.db.exists(
			"Salary Slip Field Master",
			{
				"source_type": self.source_type,
				"slip_field": self.slip_field or "",
				"salary_component": self.salary_component or "",
				"name": ("!=", self.name),
			},
		)
		if dup:
			frappe.throw(_("{0} already points to the same value").format(frappe.bold(dup)))
