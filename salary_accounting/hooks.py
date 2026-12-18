app_name = "salary_accounting"
app_title = "Salary Accounting"
app_publisher = "Faizan"
app_description = "Employee-wise accounting template that auto-posts a Journal Entry from a Salary Slip"
app_email = "Faizanahmed1295@gmail.com"
app_license = "mit"

required_apps = ["frappe", "erpnext", "hrms"]

after_install = "salary_accounting.setup.after_install"
after_migrate = "salary_accounting.setup.after_migrate"

doc_events = {
	"Salary Slip": {
		"before_submit": "salary_accounting.salary_accounting.posting.before_submit",
		"on_submit": "salary_accounting.salary_accounting.posting.on_submit",
		"on_cancel": "salary_accounting.salary_accounting.posting.on_cancel",
	},
	"Custom Field": {"after_insert": "salary_accounting.setup.on_custom_field_insert"},
	"Salary Component": {"after_insert": "salary_accounting.setup.on_salary_component_insert"},
}
