frappe.ui.form.on("Employee Salary Accounting Template", {
	setup(frm) {
		const acc = () => ({ filters: { company: frm.doc.company, is_group: 0, disabled: 0 } });
		frm.set_query("debit_account", "details", acc);
		frm.set_query("credit_account", "details", acc);
		frm.set_query("employee", "employees", () => ({ filters: { company: frm.doc.company, status: "Active" } }));
		frm.set_query("cost_center", "details", () => ({ filters: { company: frm.doc.company, is_group: 0 } }));
	},
	refresh(frm) {
		frm.add_custom_button(__("Get Employees"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Add Employees"),
				fields: [
					{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department" },
					{ fieldname: "designation", label: __("Designation"), fieldtype: "Link", options: "Designation" },
					{ fieldname: "branch", label: __("Branch"), fieldtype: "Link", options: "Branch" },
				],
				primary_action_label: __("Add"),
				primary_action(v) {
					const filters = { company: frm.doc.company, status: "Active" };
					["department", "designation", "branch"].forEach((k) => v[k] && (filters[k] = v[k]));
					frappe.db.get_list("Employee", { filters, fields: ["name"], limit: 0 }).then((rows) => {
						const have = new Set((frm.doc.employees || []).map((r) => r.employee));
						rows.filter((r) => !have.has(r.name)).forEach((r) => frm.add_child("employees", { employee: r.name }));
						frm.refresh_field("employees");
						d.hide();
					});
				},
			});
			d.show();
		});
	},
});

frappe.ui.form.on("Salary Accounting Detail", {
	salary_slip_field(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.salary_slip_field) return;
		frappe.db.get_value("Salary Slip Field Master", row.salary_slip_field, "source_type", (r) => {
			if (r.source_type === "Earning Component") frappe.model.set_value(cdt, cdn, "account_type", "Earning");
			else if (r.source_type === "Deduction Component") frappe.model.set_value(cdt, cdn, "account_type", "Deduction");
		});
	},
});
