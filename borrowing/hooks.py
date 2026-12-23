app_name = "borrowing"
app_title = "Borrowing"
app_publisher = "Aakvatech"
app_description = "Manage money borrowed by the company: principal, interest accrual, repayments and payables"
app_email = "info@aakvatech.com"
app_license = "gpl-3.0"

required_apps = ["erpnext"]

app_logo_url = "/assets/borrowing/images/borrowing-logo.svg"
app_home = "/desk/borrowing"

# Navigation
# ------------------
# The apps screen icon is declared here. The rest of the desk navigation is shipped as records:
#   dock/borrowing/borrowing.json                  the rail on the left of the desk
#   borrowing/sidebar/borrowing/borrowing.json     the module's sidebar
#   borrowing/workspace/borrowing/borrowing.json   the landing page
#   desktop_icon/borrowing.json                    for sites that still use the icon grid
add_to_apps_screen = [
	{
		"name": app_name,
		"logo": app_logo_url,
		"title": app_title,
		"route": app_home,
		"has_permission": "borrowing.permissions.has_app_permission",
	}
]

scheduler_events = {
	"daily_long": ["borrowing.tasks.daily"],
}

before_tests = "borrowing.tests.setup.before_tests"

export_python_type_annotations = True
require_type_annotated_api_methods = True
