import json

from odoo import Command
from odoo.tests import HttpCase, new_test_user, tagged

# Polls the open form until every check passes, or reports the ones that don't.
CHECK_JS = """
const checks = %s;
const field = (name) => document.querySelector(`.o_form_view .o_field_widget[name="${name}"]`);
const visible = (selector) => [...document.querySelectorAll(selector)].some((el) => el.offsetParent);
const tests = {
    step: (label) => (field("sedres_step_id")?.querySelector(".o_arrow_button_current")?.textContent || "").includes(label),
    waiting_for: (name) => (field("sedres_next_user_id")?.textContent || "").includes(name),
    button: (name) => visible(`.o_form_statusbar button[name="${name}"]`),
    no_button: (name) => !visible(`.o_form_statusbar button[name="${name}"]`),
    flow_button: (id) => visible(`.o_form_statusbar button.o_sedres_transition_${id}`),
    no_flow_button: (id) => !visible(`.o_form_statusbar button.o_sedres_transition_${id}`),
    price_check: (label) => [...document.querySelectorAll('.o_data_row td[name="sedres_price_status"]')]
        .some((td) => td.textContent.includes(label)),
};
const failed = () => checks.filter(([kind, arg]) => !tests[kind](arg));
const start = Date.now();
const run = () => {
    if (document.querySelector(".o_form_view .o_form_statusbar") && !failed().length) {
        console.log("test successful");
    } else if (Date.now() - start > 45000) {
        console.error("Failed checks: " + JSON.stringify(failed()));
    } else {
        setTimeout(run, 250);
    }
};
run();
"""

# Waits until the form shows the field (opening the notebook tab first, if given).
FORM_LOADED_JS = """
const [want, tabLabel] = %s;
const start = Date.now();
const run = () => {
    const tab = tabLabel && [...document.querySelectorAll(".o_notebook .nav-link")]
        .find((a) => a.textContent.includes(tabLabel));
    if (tab && !tab.classList.contains("active")) {
        tab.click();
    }
    if (document.querySelector(`.o_form_view .o_field_widget[name="${want}"]`)) {
        console.log("test successful");
    } else if (Date.now() - start > 45000) {
        console.error("Field not shown: " + want);
    } else {
        setTimeout(run, 250);
    }
};
run();
"""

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

# The Sales Dashboard: its 4 panels, each showing its chart or list.
DASHBOARD_JS = """
const start = Date.now();
const run = () => {
    const panels = [...document.querySelectorAll(".o-dashboard-action")];
    const shown = panels.filter((panel) => panel.querySelector(".o_graph_renderer, .o_list_renderer, .o_view_nocontent"));
    const invalid = document.body.textContent.includes("Invalid action");
    if (panels.length === 4 && shown.length === 4 && !invalid) {
        console.log("test successful");
    } else if (invalid || Date.now() - start > 45000) {
        console.error(`Dashboard: ${panels.length} panels, ${shown.length} shown, invalid action: ${invalid}`);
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


# Checks the page's language (direction, the switch's label, a text of the form), then
# clicks the language switch. Succeeds when the server has changed the language, just
# before the page reloads in it.
LANGUAGE_SWITCH_JS = """
const [rtl, label, text] = %s;
const origOpen = XMLHttpRequest.prototype.open;
XMLHttpRequest.prototype.open = function (method, url, ...rest) {
    if (String(url).includes("sedres_switch_language")) {
        this.addEventListener("load", () => this.status === 200
            ? console.log("test successful")
            : console.error("The language switch failed: " + this.status));
    }
    return origOpen.call(this, method, url, ...rest);
};
const start = Date.now();
const state = () => {
    const button = document.querySelector(".o_sedres_language_switch");
    return {
        rtl: document.body.classList.contains("o_rtl"),
        label: button?.textContent.trim(),
        text: Boolean(document.querySelector(".o_form_view")?.textContent.includes(text)),
    };
};
const run = () => {
    const now = state();
    if (now.rtl === rtl && now.label === label && now.text) {
        document.querySelector(".o_sedres_language_switch").click();
    } else if (Date.now() - start > 45000) {
        console.error("Not the expected language: " + JSON.stringify(now));
    } else {
        setTimeout(run, 250);
    }
};
run();
"""


@tagged('post_install', '-at_install')
class TestSedresUi(HttpCase):

    def test_quotation_form_for_each_role(self):
        ref = self.env.ref
        roles = {
            key: ref(f'sedres_sales.role_{key}')
            for key in ('sales_rep', 'sales_admin', 'marketing_manager', 'sales_manager')
        }
        rep = new_test_user(self.env, 'sedres_rep', groups='base.group_user', name="Rep Khalid")
        admin = new_test_user(self.env, 'sedres_admin', groups='base.group_user', name="Admin Noura")
        marketing = new_test_user(self.env, 'sedres_mkt', groups='base.group_user', name="Mkt Faisal")
        manager = new_test_user(self.env, 'sedres_mgr', groups='base.group_user', name="Mgr Hassan")
        for user, role in [(rep, 'sales_rep'), (admin, 'sales_admin'), (marketing, 'marketing_manager'),
                           (manager, 'sales_manager')]:
            user.sedres_role_ids = roles[role]
        team = self.env['crm.team'].create({
            'name': 'Sedres UI Team',
            'sedres_flow_id': ref('sedres_sales.flow_sedres').id,
            'sedres_role_user_ids': [
                Command.create({'role_id': roles['sales_admin'].id, 'user_id': admin.id}),
                Command.create({'role_id': roles['marketing_manager'].id, 'user_id': marketing.id}),
                Command.create({'role_id': roles['sales_manager'].id, 'user_id': manager.id}),
            ],
        })
        product = self.env['product.product'].create({
            'name': 'Glycerine 99.5%', 'default_code': 'GLY-99', 'list_price': 1650.0,
        })
        pricelist = self.env['product.pricelist'].create({'name': 'Sedres UI Price List'})
        order = self.env['sale.order'].with_user(rep).create({
            'partner_id': self.env['res.partner'].create({'name': 'Red Sea Cleaning'}).id,
            'team_id': team.id,
            'user_id': rep.id,
            'pricelist_id': pricelist.id,
            'order_line': [Command.create({'product_id': product.id, 'product_uom_qty': 8})],
        })
        for button, user in [('tr_codes_ready', rep), ('tr_submit', admin)]:
            order.with_user(user).with_context(
                sedres_transition_id=ref(f'sedres_sales.{button}').id,
            ).action_sedres_transition()
        self.assertEqual(order.sedres_step_id, ref('sedres_sales.step_price_approval'))

        approve = ref('sedres_sales.tr_approve_prices').id
        send_back = ref('sedres_sales.tr_price_send_back').id
        url = f'/odoo/action-sale.action_quotations_with_onboarding/{order.id}'
        common = [
            ['step', 'Price Approval'],
            ['waiting_for', 'Mkt Faisal'],
            ['price_check', 'Not in Price List'],
            ['no_button', 'action_confirm'],
        ]
        for login, checks in [
            ('sedres_mkt', [['flow_button', approve], ['flow_button', send_back]]),
            ('sedres_rep', [['no_flow_button', approve], ['no_flow_button', send_back],
                            ['no_button', 'action_quotation_send']]),
            ('sedres_admin', [['no_flow_button', approve], ['no_flow_button', send_back]]),
            ('sedres_mgr', [['no_flow_button', approve]]),
        ]:
            with self.subTest(login=login):
                self.browser_js(url, CHECK_JS % json.dumps(common + checks), login=login, timeout=90)

    def test_setup_screens_open(self):
        """The admin's screens: a flow (with a button's details), a role, a team, a user."""
        ref = self.env.ref
        open_button_js = """
            const start = Date.now();
            const run = () => {
                const modal = document.querySelector(".modal .o_form_view");
                if (modal && modal.querySelector('.o_field_widget[name="from_step_ids"]')) {
                    console.log("test successful");
                    return;
                }
                const tab = [...document.querySelectorAll(".o_notebook .nav-link")].find((a) => a.textContent.includes("Buttons"));
                const row = document.querySelector('.o_field_widget[name="transition_ids"] .o_data_row td.o_data_cell');
                if (row) {
                    row.click();
                } else if (tab) {
                    tab.click();
                }
                if (Date.now() - start > 45000) {
                    console.error("The flow's button didn't open");
                } else {
                    setTimeout(run, 300);
                }
            };
            run();
        """
        self.browser_js(
            f"/odoo/action-sedres_sales.sedres_flow_action/{ref('sedres_sales.flow_sedres').id}",
            open_button_js, login='admin', timeout=90,
        )
        for url, field, tab in [
            (f"/odoo/action-sedres_sales.sedres_role_action/{ref('sedres_sales.role_sales_admin').id}", 'user_ids', ''),
            (f"/odoo/action-sales_team.crm_team_action_config/{ref('sales_team.team_sales_department').id}",
             'sedres_role_user_ids', 'Sales Flow'),
            (f"/odoo/action-base.action_res_users/{ref('base.user_admin').id}", 'sedres_role_ids', ''),
        ]:
            with self.subTest(url=url):
                self.browser_js(url, FORM_LOADED_JS % json.dumps([field, tab]), login='admin', timeout=90)

    def test_email_screens_open(self):
        """Customer emails, email types, sent emails, the team's address, and Send Sales
        Email from a quotation's Actions menu."""
        ref = self.env.ref
        customer = self.env['res.partner'].create({'name': 'Najd Water', 'email': 'buyer@najdwater.example'})
        email = self.env['sedres.email'].create({
            'name': 'Please send the SDS of IPA 99%', 'email_from': 'buyer@najdwater.example',
            'body': '<p>Please send the SDS.</p>',
        })
        order = self.env['sale.order'].create({'partner_id': customer.id})
        Email = self.env['sedres.email']
        Email.create({'name': 'SDS of Solvent X', 'email_from': 'buyer@najdwater.example'}).action_sedres_done()
        Email.create({'name': 'COA required for batch 2311', 'email_from': 'buyer@najdwater.example'})
        self.browser_js("/odoo/action-sedres_sales.sedres_email_action", MAILBOX_JS % json.dumps(
            ["Request for SDS", ["Please send the SDS of IPA 99%", "SDS of Solvent X"], "COA required",
             "Meeting Request"],
        ), login='admin', timeout=90)
        for url, field, tab in [
            (f"/odoo/action-sedres_sales.sedres_email_action/{email.id}", 'type_id', ''),
            (f"/odoo/action-sedres_sales.sedres_email_type_in_action/{ref('sedres_sales.email_type_sds').id}",
             'rules', ''),
            (f"/odoo/action-sedres_sales.sedres_email_type_out_action/"
             f"{ref('sedres_sales.email_type_out_po_processing').id}", 'template_id', ''),
            (f"/odoo/action-sales_team.crm_team_action_config/{ref('sales_team.team_sales_department').id}",
             'sedres_email_alias_name', 'Sales Flow'),
        ]:
            with self.subTest(url=url):
                self.browser_js(url, FORM_LOADED_JS % json.dumps([field, tab]), login='admin', timeout=90)
        self.browser_js("/odoo/action-sedres_sales.sedres_sent_email_action", LIST_LOADED_JS,
                        login='admin', timeout=90)
        self.browser_js("/odoo/action-sedres_sales.sedres_sent_email_action", MAILBOX_JS % json.dumps(
            ["Meeting Request", [], None, "Request for SDS"],
        ), login='admin', timeout=90)
        self.browser_js(f"/odoo/action-sale.action_quotations_with_onboarding/{order.id}",
                        SEND_SALES_EMAIL_JS, login='admin', timeout=90)
        self.browser_js("/odoo/action-sedres_sales.sedres_dashboard_action", DASHBOARD_JS,
                        login='admin', timeout=90)

    def test_page_after_the_switch_is_right_to_left(self):
        """The page the switch reloads already has the right-to-left styles, not only
        the next one."""
        user = new_test_user(self.env, 'sedres_switcher', groups='sales_team.group_sale_salesman')
        self.authenticate(user.login, user.login)
        page = self.url_open('/odoo', timeout=120).text
        self.assertNotIn('.rtl.min.css', page)
        self.make_jsonrpc_request('/web/dataset/call_kw/res.users/sedres_switch_language', {
            'model': 'res.users', 'method': 'sedres_switch_language', 'args': [], 'kwargs': {},
        })
        page = self.url_open('/odoo', timeout=120).text
        self.assertIn('web.assets_web.rtl.min.css', page)

    def test_language_switch(self):
        """An Arabic user sees the screens right to left, in Arabic, and switches to
        English in one click; an English user switches to Arabic."""
        arabic_user = new_test_user(
            self.env, 'sedres_arabic', groups='sales_team.group_sale_salesman', lang='ar_001',
        )
        email = self.env['sedres.email'].create({
            'name': 'Please send the SDS of IPA 99%', 'email_from': 'buyer@najdwater.example',
        })
        email.user_id = arabic_user
        # The first Arabic page builds the right-to-left styles: build them first, so
        # the page doesn't wait for them.
        for bundle in ('web.assets_web', 'web.assets_web_print'):
            self.env['ir.qweb']._get_asset_bundle(bundle, js=False, rtl=True).css()
        url = f"/odoo/action-sedres_sales.sedres_email_action/{email.id}"
        for user, rtl, label, text, after in [
            (arabic_user, True, "English", "للإنجاز", 'en_US'),
            (self.env.ref('base.user_admin'), False, "العربية", "To Do", 'ar_001'),
        ]:
            with self.subTest(login=user.login):
                self.browser_js(url, LANGUAGE_SWITCH_JS % json.dumps([rtl, label, text]),
                                login=user.login, timeout=90)
                user.invalidate_recordset(['lang'])
                self.assertEqual(user.lang, after)
