import json

from odoo import Command
from odoo.tests import HttpCase, new_test_user, tagged

from .common import FORM_LOADED_JS

# Polls the open form until every check passes, or reports the ones that don't.
CHECK_JS = """
const checks = %s;
const field = (name) => document.querySelector(`.o_form_view .o_field_widget[name="${name}"]`);
const visible = (selector) => [...document.querySelectorAll(selector)].some((el) => el.offsetParent);
const tests = {
    step: (label) => (field("sale_flow_step_id")?.querySelector(".o_arrow_button_current")?.textContent || "").includes(label),
    waiting_for: (name) => (field("sale_flow_next_user_id")?.textContent || "").includes(name),
    button: (name) => visible(`.o_form_statusbar button[name="${name}"]`),
    no_button: (name) => !visible(`.o_form_statusbar button[name="${name}"]`),
    flow_button: (id) => visible(`.o_form_statusbar button.o_sale_flow_transition_${id}`),
    no_flow_button: (id) => !visible(`.o_form_statusbar button.o_sale_flow_transition_${id}`),
    price_check: (label) => [...document.querySelectorAll('.o_data_row td[name="sale_flow_price_status"]')]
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


@tagged('post_install', '-at_install')
class TestSaleFlowUi(HttpCase):

    def test_quotation_form_for_each_role(self):
        ref = self.env.ref
        roles = {
            key: ref(f'sale_flow.role_{key}')
            for key in ('sales_rep', 'sales_admin', 'marketing_manager', 'sales_manager')
        }
        rep = new_test_user(self.env, 'sale_flow_rep', groups='base.group_user', name="Rep Khalid")
        admin = new_test_user(self.env, 'sale_flow_admin', groups='base.group_user', name="Admin Noura")
        marketing = new_test_user(self.env, 'sale_flow_mkt', groups='base.group_user', name="Mkt Faisal")
        manager = new_test_user(self.env, 'sale_flow_mgr', groups='base.group_user', name="Mgr Hassan")
        for user, role in [(rep, 'sales_rep'), (admin, 'sales_admin'), (marketing, 'marketing_manager'),
                           (manager, 'sales_manager')]:
            user.sale_flow_role_ids = roles[role]
        team = self.env['crm.team'].create({
            'name': 'UI Test Team',
            'sale_flow_id': ref('sale_flow.flow_rfq_to_sale_order').id,
            'sale_flow_role_user_ids': [
                Command.create({'role_id': roles['sales_admin'].id, 'user_id': admin.id}),
                Command.create({'role_id': roles['marketing_manager'].id, 'user_id': marketing.id}),
                Command.create({'role_id': roles['sales_manager'].id, 'user_id': manager.id}),
            ],
        })
        product = self.env['product.product'].create({
            'name': 'Glycerine 99.5%', 'default_code': 'GLY-99', 'list_price': 1650.0,
        })
        pricelist = self.env['product.pricelist'].create({'name': 'UI Test Price List'})
        order = self.env['sale.order'].with_user(rep).create({
            'partner_id': self.env['res.partner'].create({'name': 'Red Sea Cleaning'}).id,
            'team_id': team.id,
            'user_id': rep.id,
            'pricelist_id': pricelist.id,
            'order_line': [Command.create({'product_id': product.id, 'product_uom_qty': 8})],
        })
        for button, user in [('tr_codes_ready', rep), ('tr_submit', admin)]:
            order.with_user(user).with_context(
                sale_flow_transition_id=ref(f'sale_flow.{button}').id,
            ).action_sale_flow_transition()
        self.assertEqual(order.sale_flow_step_id, ref('sale_flow.step_price_approval'))

        approve = ref('sale_flow.tr_approve_prices').id
        send_back = ref('sale_flow.tr_price_send_back').id
        url = f'/odoo/action-sale.action_quotations_with_onboarding/{order.id}'
        common = [
            ['step', 'Price Approval'],
            ['waiting_for', 'Mkt Faisal'],
            ['price_check', 'Not in Price List'],
            ['no_button', 'action_confirm'],
        ]
        for login, checks in [
            ('sale_flow_mkt', [['flow_button', approve], ['flow_button', send_back]]),
            ('sale_flow_rep', [['no_flow_button', approve], ['no_flow_button', send_back],
                            ['no_button', 'action_quotation_send']]),
            ('sale_flow_admin', [['no_flow_button', approve], ['no_flow_button', send_back]]),
            ('sale_flow_mgr', [['no_flow_button', approve]]),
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
            f"/odoo/action-sale_flow.sale_flow_action/{ref('sale_flow.flow_rfq_to_sale_order').id}",
            open_button_js, login='admin', timeout=90,
        )
        for url, field, tab in [
            (f"/odoo/action-sale_flow.sale_flow_role_action/{ref('sale_flow.role_sales_admin').id}", 'user_ids', ''),
            (f"/odoo/action-sales_team.crm_team_action_config/{ref('sales_team.team_sales_department').id}",
             'sale_flow_role_user_ids', 'Sales Flow'),
            (f"/odoo/action-base.action_res_users/{ref('base.user_admin').id}", 'sale_flow_role_ids', ''),
        ]:
            with self.subTest(url=url):
                self.browser_js(url, FORM_LOADED_JS % json.dumps([field, tab]), login='admin', timeout=90)

    def test_dashboard_opens(self):
        """The Sales Dashboard shows its four panels."""
        self.browser_js("/odoo/action-sale_flow.sale_flow_dashboard_action", DASHBOARD_JS,
                        login='admin', timeout=90)
