from lxml import etree

from odoo import Command
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools.safe_eval import safe_eval


@tagged('post_install', '-at_install')
class TestSaleFlowDashboard(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ref = cls.env.ref
        cls.manager = new_test_user(
            cls.env, 'sale_flow_dash_manager', groups='base.group_user',
        )
        cls.manager.group_ids = [Command.link(ref('sale_flow.role_sales_manager').group_id.id)]
        cls.team = cls.env['crm.team'].create({
            'name': 'Dashboard Test Team', 'sale_flow_id': ref('sale_flow.flow_rfq_to_sale_order').id,
        })
        cls.customer = cls.env['res.partner'].create({'name': 'Gulf Coatings'})

    def _panels(self):
        """{panel title: (model, domain)} of the Sales Dashboard."""
        view = self.env.ref('sale_flow.sale_flow_dashboard_view')
        arch = etree.fromstring(self.env['board.board'].with_user(self.manager).get_view(view.id)['arch'])
        panels = {}
        for node in arch.iter('action'):
            action = self.env['ir.actions.act_window'].browse(int(node.get('name')))
            self.assertTrue(action.exists(), node.get('string'))
            panels[node.get('string')] = (action.res_model, safe_eval(node.get('domain')))
        return panels

    def test_panels(self):
        panels = self._panels()
        self.assertEqual(list(panels), [
            "RFQs in CRM: Opportunities by Stage", "RFQ Status: Quotations by Step",
            "Pending Approvals", "PO Pipeline: Orders by Step",
        ])
        for title, (model, domain) in panels.items():
            with self.subTest(panel=title):
                self.env[model].with_user(self.manager).search_count(domain)

    def test_quotations_on_the_dashboard(self):
        """A quotation shows in the panel of its step, as it moves through the flow."""
        ref = self.env.ref
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'team_id': self.team.id})
        panels = self._panels()

        def where():
            return [title for title, (model, domain) in panels.items()
                    if model == 'sale.order' and order in self.env[model].search(domain)]

        self.assertEqual(order.sale_flow_step_id, ref('sale_flow.step_codes'))
        self.assertEqual(where(), ["RFQ Status: Quotations by Step"])
        for step, expected in [
            ('step_price_approval', ["RFQ Status: Quotations by Step", "Pending Approvals"]),
            ('step_sent', ["RFQ Status: Quotations by Step"]),
            ('step_po_check', ["PO Pipeline: Orders by Step"]),
            ('step_so_approval', ["Pending Approvals", "PO Pipeline: Orders by Step"]),
            ('step_approved', []),
        ]:
            order._sale_flow_move(ref(f'sale_flow.{step}'), description="Test")
            self.assertEqual(where(), expected, step)

    def test_dashboard_menu(self):
        menu = self.env.ref('sale_flow.menu_sale_flow_dashboard')
        self.assertEqual(menu.action, self.env.ref('sale_flow.sale_flow_dashboard_action'))
        visible = self.env['ir.ui.menu'].with_user(self.manager)._visible_menu_ids()
        self.assertIn(menu.id, visible, "The Sales Manager sees it, without the Sales administrator group")
