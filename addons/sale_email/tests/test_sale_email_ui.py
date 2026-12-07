import json

from odoo.tests import HttpCase, tagged

from odoo.addons.sale_flow.tests.common import FORM_LOADED_JS

# Opens Send Sales Email from the form's Actions menu, and waits for its window.
SEND_SALES_EMAIL_JS = """
const start = Date.now();
let lastToggle = 0;
const run = () => {
    if (document.querySelector('.modal .o_form_view .o_field_widget[name="type_id"]')) {
        console.log("test successful");
        return;
    }
    const item = [...document.querySelectorAll(".o-dropdown-item, .o_menu_item, .dropdown-item")]
        .find((el) => el.textContent.trim() === "Send Sales Email");
    const toggle = document.querySelector(".o_form_view .o_cp_action_menus button, .o_control_panel .o_cp_action_menus button");
    if (item) {
        item.click();
    } else if (toggle && Date.now() - lastToggle > 1500) {
        lastToggle = Date.now();
        toggle.click();
    }
    if (Date.now() - start > 45000) {
        console.error("Send Sales Email didn't open");
    } else {
        setTimeout(run, 300);
    }
};
run();
"""

# Waits until the list (or its empty-list help) is shown.
LIST_LOADED_JS = """
const start = Date.now();
const run = () => {
    if (document.querySelector(".o_list_view, .o_view_nocontent")) {
        console.log("test successful");
    } else if (Date.now() - start > 45000) {
        console.error("List not shown");
    } else {
        setTimeout(run, 250);
    }
};
run();
"""

# Opens a mailbox on the left of a list, and checks the emails it shows. Also checks that
# a mailbox of the other direction isn't there.
MAILBOX_JS = """
const [mailbox, wantRows, notRow, notMailbox] = %s;
const start = Date.now();
let opened = false;
const run = () => {
    const boxes = [...document.querySelectorAll(".o_search_panel_category_value_header")];
    const box = boxes.find((b) => b.textContent.includes(mailbox));
    const rows = [...document.querySelectorAll(".o_list_view .o_data_row")].map((r) => r.textContent);
    if (box && !opened) {
        opened = true;
        box.click();
    } else if (opened && box.classList.contains("active")
               && wantRows.every((want) => rows.some((row) => row.includes(want)))
               && !(notRow && rows.some((row) => row.includes(notRow)))
               && !boxes.some((b) => b.textContent.includes(notMailbox))) {
        console.log("test successful");
        return;
    }
    if (Date.now() - start > 45000) {
        console.error("Mailbox not as expected: " + JSON.stringify({
            mailboxes: boxes.map((b) => b.textContent.trim()), rows,
        }));
    } else {
        setTimeout(run, 250);
    }
};
run();
"""


@tagged('post_install', '-at_install')
class TestSaleEmailUi(HttpCase):

    def test_email_screens_open(self):
        """Customer emails and their mailboxes, email types, sent emails, the team's
        address, and Send Sales Email from a quotation's Actions menu."""
        ref = self.env.ref
        customer = self.env['res.partner'].create({'name': 'Najd Water', 'email': 'buyer@najdwater.example'})
        email = self.env['sale.email'].create({
            'name': 'Please send the SDS of IPA 99%', 'email_from': 'buyer@najdwater.example',
            'body': '<p>Please send the SDS.</p>',
        })
        order = self.env['sale.order'].create({'partner_id': customer.id})
        Email = self.env['sale.email']
        Email.create({'name': 'SDS of Solvent X', 'email_from': 'buyer@najdwater.example'}).action_done()
        Email.create({'name': 'COA required for batch 2311', 'email_from': 'buyer@najdwater.example'})
        self.browser_js("/odoo/action-sale_email.sale_email_action", MAILBOX_JS % json.dumps(
            ["Request for SDS", ["Please send the SDS of IPA 99%", "SDS of Solvent X"], "COA required",
             "Meeting Request"],
        ), login='admin', timeout=90)
        for url, field, tab in [
            (f"/odoo/action-sale_email.sale_email_action/{email.id}", 'type_id', ''),
            (f"/odoo/action-sale_email.sale_email_type_in_action/{ref('sale_email.email_type_sds').id}",
             'rules', ''),
            (f"/odoo/action-sale_email.sale_email_type_out_action/"
             f"{ref('sale_email.email_type_out_po_processing').id}", 'template_id', ''),
            (f"/odoo/action-sales_team.crm_team_action_config/{ref('sales_team.team_sales_department').id}",
             'sale_email_alias_name', 'Sales Flow'),
        ]:
            with self.subTest(url=url):
                self.browser_js(url, FORM_LOADED_JS % json.dumps([field, tab]), login='admin', timeout=90)
        self.browser_js("/odoo/action-sale_email.sale_email_sent_action", LIST_LOADED_JS,
                        login='admin', timeout=90)
        self.browser_js("/odoo/action-sale_email.sale_email_sent_action", MAILBOX_JS % json.dumps(
            ["Meeting Request", [], None, "Request for SDS"],
        ), login='admin', timeout=90)
        self.browser_js(f"/odoo/action-sale.action_quotations_with_onboarding/{order.id}",
                        SEND_SALES_EMAIL_JS, login='admin', timeout=90)
