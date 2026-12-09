from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestSaleFlow(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ref = cls.env.ref
        cls.role_rep = ref('sale_flow.role_sales_rep')
        cls.role_admin = ref('sale_flow.role_sales_admin')
        cls.role_marketing = ref('sale_flow.role_marketing_manager')
        cls.role_manager = ref('sale_flow.role_sales_manager')
        cls.flow = ref('sale_flow.flow_rfq_to_sale_order')
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def user(login, *roles):
            return Users.create({
                'name': login.title(),
                'login': login,
                'email': f'{login}@sales.example',
                'group_ids': [Command.set([ref('base.group_user').id] + [role.group_id.id for role in roles])],
            })

        cls.rep = user('rep', cls.role_rep)
        cls.rep2 = user('rep2', cls.role_rep)
        cls.admin = user('salesadmin', cls.role_admin)
        cls.marketing = user('marketing', cls.role_marketing)
        cls.manager = user('salesmanager', cls.role_manager)
        cls.team = cls.env['crm.team'].create({
            'name': 'Flow Test Team',
            'sale_flow_id': cls.flow.id,
            'sale_flow_role_user_ids': [
                Command.create({'role_id': cls.role_admin.id, 'user_id': cls.admin.id}),
                Command.create({'role_id': cls.role_marketing.id, 'user_id': cls.marketing.id}),
                Command.create({'role_id': cls.role_manager.id, 'user_id': cls.manager.id}),
            ],
        })
        cls.customer = cls.env['res.partner'].create({
            'name': 'Gulf Coatings', 'email': 'buyer@gulfcoatings.example',
        })
        cls.listed = cls.env['product.product'].create({
            'name': 'Solvent X', 'default_code': 'SX-100', 'list_price': 100.0,
        })
        cls.unlisted = cls.env['product.product'].create({
            'name': 'Resin Y', 'default_code': 'RY-200', 'list_price': 50.0,
        })
        cls.pricelist = cls.env['product.pricelist'].create({
            'name': 'Flow Test Price List',
            'item_ids': [Command.create({
                'applied_on': '0_product_variant', 'product_id': cls.listed.id,
                'compute_price': 'fixed', 'fixed_price': 90.0,
            })],
        })
        cls.step_type = ref('sale_flow.mail_act_sale_flow_step')

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _quotation(self, product=None, team=None):
        return self.env['sale.order'].with_user(self.rep).create({
            'partner_id': self.customer.id,
            'team_id': (team or self.team).id,
            'user_id': self.rep.id,
            'pricelist_id': self.pricelist.id,
            'order_line': [Command.create({
                'product_id': (product or self.listed).id, 'product_uom_qty': 10,
            })],
        })

    def _button(self, name):
        return self.env.ref(f'sale_flow.{name}')

    def _step(self, name):
        return self.env.ref(f'sale_flow.step_{name}')

    def _press(self, order, user, button):
        if isinstance(button, str):
            button = self._button(button)
        return order.with_user(user).with_context(sale_flow_transition_id=button.id).action_sale_flow_transition()

    def _press_with_reason(self, order, user, button, reason):
        action = self._press(order, user, button)
        self.assertEqual(action['res_model'], 'sale.flow.reason')
        self.env['sale.flow.reason'].with_user(user).with_context(action['context']).create({
            'reason': reason,
        }).action_confirm_reason()

    def _step_activities(self, order):
        return order.activity_ids.filtered(lambda a: a.activity_type_id == self.step_type)

    def _send(self, order):
        """Email the quotation through the composer, as the rep does on screen."""
        action = order.with_user(self.rep).action_quotation_send()
        composer = Form(
            self.env['mail.compose.message'].with_user(self.rep).with_context(action['context'])
        ).save()
        composer.action_send_mail()
        return composer

    def _to_ready(self, order):
        self._press(order, self.rep, 'tr_codes_ready')
        self._press(order, self.admin, 'tr_submit')
        self._press(order, self.rep, 'tr_rep_checked')

    def _to_po_check(self, order):
        self._to_ready(order)
        self._send(order)
        order.client_order_ref = 'PO-7781'
        self._press(order, self.admin, 'tr_po_received')

    def _to_so_approval(self, order):
        self._to_po_check(order)
        self._press(order, self.rep, 'tr_go_signal')
        self._press(order, self.admin, 'tr_generate_so')

    # ------------------------------------------------------------------
    # The starting flow
    # ------------------------------------------------------------------

    def test_full_flow_with_price_list_prices(self):
        order = self._quotation()
        self.assertEqual(order.sale_flow_id, self.flow)
        self.assertEqual(order.sale_flow_step_id, self._step('codes'))
        self.assertEqual(order.sale_flow_next_user_id, self.rep)
        self.assertEqual(order.order_line.price_unit, 90.0)
        self.assertEqual(order.order_line.sale_flow_price_status, 'listed')
        self.assertEqual(self._step_activities(order).user_id, self.rep)
        self.assertEqual(order.with_user(self.rep).sale_flow_transition_ids, self._button('tr_codes_ready'))
        self.assertEqual(order.with_user(self.admin).sale_flow_transition_ids, self._button('tr_codes_ready'))
        self.assertFalse(order.with_user(self.manager).sale_flow_transition_ids)

        self._press(order, self.rep, 'tr_codes_ready')
        self.assertEqual(order.sale_flow_step_id, self._step('pricing'))
        self.assertEqual(order.sale_flow_next_user_id, self.admin)
        self.assertEqual(order.sale_flow_waiting_role_id, self.role_admin)
        self.assertEqual(self._step_activities(order).user_id, self.admin)

        self._press(order, self.admin, 'tr_submit')
        self.assertEqual(order.sale_flow_step_id, self._step('rep_check'), "All prices are in the price list")
        self._press(order, self.rep, 'tr_rep_checked')
        self.assertEqual(order.sale_flow_step_id, self._step('ready'))

        composer = self._send(order)
        self.assertEqual(composer.partner_cc_ids, self.admin.partner_id, "The Sales Admin gets a copy")
        self.assertEqual(order.state, 'sent')
        self.assertEqual(order.sale_flow_step_id, self._step('sent'))
        self.assertFalse(order.sale_flow_next_user_id, "Waiting for the customer's PO")

        with self.assertRaises(UserError, msg="The PO number is needed"):
            self._press(order, self.admin, 'tr_po_received')
        order.client_order_ref = 'PO-7781'
        self._press(order, self.admin, 'tr_po_received')
        self.assertEqual(order.sale_flow_step_id, self._step('po_check'))
        self._press(order, self.rep, 'tr_go_signal')
        self._press(order, self.admin, 'tr_generate_so')
        self.assertEqual(order.sale_flow_next_user_id, self.manager)
        self.assertEqual(order.state, 'sent', "Not confirmed before the Sales Manager approves")

        self._press(order, self.manager, 'tr_approve_so')
        self.assertEqual(order.state, 'sale')
        self.assertEqual(order.sale_flow_step_id, self._step('approved'))
        self.assertFalse(self._step_activities(order), "No step left")
        logs = order.sale_flow_log_ids.sorted('id')
        self.assertEqual(
            [log.user_id.id for log in logs],
            [u.id for u in (self.rep, self.admin, self.rep, self.rep, self.admin, self.rep, self.admin, self.manager)],
        )
        self.assertEqual(logs[3].description, "Emailed to the customer")

    def test_product_not_in_price_list_needs_marketing_manager(self):
        order = self._quotation(product=self.unlisted)
        self.assertEqual(order.order_line.sale_flow_price_status, 'unlisted')
        self._press(order, self.rep, 'tr_codes_ready')
        self._press(order, self.admin, 'tr_submit')
        self.assertEqual(order.sale_flow_step_id, self._step('price_approval'))
        self.assertEqual(self._step_activities(order).user_id, self.marketing)
        with self.assertRaises(UserError, msg="Only the Marketing Manager approves prices"):
            self._press(order, self.admin, 'tr_approve_prices')

        order.order_line.with_user(self.marketing).price_unit = 55.0
        self._press(order, self.marketing, 'tr_approve_prices')
        self.assertEqual(order.order_line.sale_flow_price_status, 'approved')
        self.assertEqual(order.sale_flow_step_id, self._step('rep_check'))

    def test_changed_price_and_discount_need_approval_again(self):
        order = self._quotation()
        self._press(order, self.rep, 'tr_codes_ready')
        line = order.order_line.with_user(self.admin)
        line.discount = 10.0
        self.assertEqual(line.sale_flow_price_status, 'changed', "A discount the price list doesn't give")
        line.discount = 0.0
        self.assertEqual(line.sale_flow_price_status, 'listed')
        line.price_unit = 80.0
        self.assertEqual(line.sale_flow_price_status, 'changed')

        self._press(order, self.admin, 'tr_submit')
        self.assertEqual(order.sale_flow_step_id, self._step('price_approval'))
        self._press(order, self.marketing, 'tr_approve_prices')
        self.assertEqual(line.sale_flow_price_status, 'approved')

        line.price_unit = 70.0
        self.assertEqual(line.sale_flow_price_status, 'changed', "Changed after the approval")
        with self.assertRaises(UserError):
            self._press(order, self.rep, 'tr_rep_checked')
        self._press_with_reason(order, self.rep, 'tr_rep_send_back', "The price changed after approval.")
        self.assertEqual(order.sale_flow_step_id, self._step('pricing'))
        self.assertEqual(self._step_activities(order).user_id, self.admin)
        self.assertTrue(any("The price changed after approval." in body for body in order.message_ids.mapped('body')))
        self.assertEqual(order.sale_flow_log_ids[:1].reason, "The price changed after approval.")

    def test_not_sent_or_confirmed_before_its_step(self):
        order = self._quotation()
        self.assertTrue(order.sale_flow_blocks_confirm)
        self.assertFalse(order.sale_flow_can_send)
        with self.assertRaises(UserError):
            order.with_user(self.rep).action_quotation_send()
        with self.assertRaises(UserError, msg="Only Approve SO confirms the order"):
            order.with_user(self.manager).action_confirm()
        self._to_so_approval(order)
        with self.assertRaises(UserError, msg="Even at SO Approval, Confirm is not the way"):
            order.with_user(self.manager).action_confirm()

    def test_roles(self):
        order = self._quotation()
        with self.assertRaises(UserError, msg="Item codes come from the salesperson or the Sales Admin"):
            self._press(order, self.marketing, 'tr_codes_ready')
        with self.assertRaises(AccessError, msg="Another rep doesn't see this quotation"):
            order.with_user(self.rep2).check_access('read')
        with self.assertRaises(UserError, msg="Nor uses its buttons"):
            self._press(order, self.rep2, 'tr_codes_ready')
        self._press(order, self.admin, 'tr_codes_ready')
        with self.assertRaises(UserError, msg="The Sales Admin prepares the quotation"):
            self._press(order, self.rep, 'tr_submit')
        self._press(order, self.admin, 'tr_submit')
        with self.assertRaises(UserError, msg="The rep checks the quotation"):
            self._press(order, self.admin, 'tr_rep_checked')
        with self.assertRaises(UserError, msg="Not a button of this step"):
            self._press(order, self.rep, 'tr_go_signal')
        self._press(order, self.rep, 'tr_rep_checked')
        self._send(order)
        order.client_order_ref = 'PO-1'
        self._press(order, self.rep, 'tr_po_received')
        with self.assertRaises(UserError, msg="The go signal is the salesman's"):
            self._press(order, self.admin, 'tr_go_signal')
        self._press(order, self.rep, 'tr_go_signal')
        with self.assertRaises(UserError, msg="The Sales Admin generates the SO"):
            self._press(order, self.rep, 'tr_generate_so')
        self._press(order, self.admin, 'tr_generate_so')
        with self.assertRaises(UserError, msg="The Sales Manager approves the SO"):
            self._press(order, self.admin, 'tr_approve_so')
        self._press(order, self.manager, 'tr_approve_so')
        self.assertEqual(order.state, 'sale')

    def test_po_clarification(self):
        order = self._quotation()
        self._to_po_check(order)
        action = self._press(order, self.rep, 'tr_po_clarify')
        composer = Form(
            self.env['mail.compose.message'].with_user(self.rep).with_context(action['context'])
        ).save()
        self.assertIn('PO-7781', composer.subject)
        self.assertEqual(composer.partner_ids, self.customer)
        composer.action_send_mail()
        self.assertEqual(order.sale_flow_step_id, self._step('po_clarify'))
        self.assertEqual(order.sale_flow_next_user_id, self.rep)
        self._press(order, self.rep, 'tr_go_signal')
        self.assertEqual(order.sale_flow_step_id, self._step('go'))

    def test_sales_manager_sends_so_back(self):
        order = self._quotation()
        self._to_so_approval(order)
        with self.assertRaises(UserError, msg="Only the Sales Manager sends it back from SO Approval"):
            self._press(order, self.admin, 'tr_so_send_back')
        self._press_with_reason(order, self.manager, 'tr_so_send_back', "Payment terms don't match the PO.")
        self.assertEqual(order.sale_flow_step_id, self._step('go'))
        self.assertEqual(order.state, 'sent')
        self.assertEqual(self._step_activities(order).user_id, self.admin)

    def test_revise_after_po_received(self):
        order = self._quotation()
        self._to_po_check(order)
        with self.assertRaises(UserError, msg="Only the salesperson or the Sales Admin revise it"):
            self._press(order, self.marketing, 'tr_revise')
        self._press_with_reason(order, self.rep, 'tr_revise', "The PO asks for 85 per unit.")
        self.assertEqual(order.sale_flow_step_id, self._step('pricing'))
        self.assertEqual(order.state, 'sent', "Still a sent quotation")

        order.order_line.with_user(self.admin).price_unit = 85.0
        self._press(order, self.admin, 'tr_submit')
        self.assertEqual(order.sale_flow_step_id, self._step('price_approval'))
        self._press(order, self.marketing, 'tr_approve_prices')
        self._press(order, self.rep, 'tr_rep_checked')
        self._press(order, self.rep, 'tr_po_received')
        self._press(order, self.rep, 'tr_go_signal')
        self._press(order, self.admin, 'tr_generate_so')
        self._press(order, self.manager, 'tr_approve_so')
        self.assertEqual(order.state, 'sale')
        self.assertEqual(order.order_line.price_unit, 85.0)

    def test_price_changed_at_go_signal_is_caught(self):
        order = self._quotation()
        self._to_po_check(order)
        self._press(order, self.rep, 'tr_go_signal')
        order.order_line.with_user(self.admin).price_unit = 75.0
        with self.assertRaises(UserError, msg="Not approved"):
            self._press(order, self.admin, 'tr_generate_so')
        self._press_with_reason(order, self.admin, 'tr_revise', "Price agreed with the customer by phone.")
        self.assertEqual(order.sale_flow_step_id, self._step('pricing'))

    def test_team_without_flow_confirms_as_usual(self):
        team = self.env['crm.team'].create({'name': 'Website'})
        order = self._quotation(team=team)
        self.assertFalse(order.sale_flow_step_id)
        self.assertFalse(order.order_line.sale_flow_price_status)
        order.with_user(self.manager).action_confirm()
        self.assertEqual(order.state, 'sale')

    def test_duplicate_starts_again(self):
        order = self._quotation()
        self._to_ready(order)
        copy = order.copy()
        self.assertEqual(copy.sale_flow_step_id, self._step('codes'))
        self.assertFalse(copy.sale_flow_log_ids)

    def test_step_history_follows_quotation_access(self):
        order = self._quotation()
        self._press(order, self.rep, 'tr_codes_ready')
        Log = self.env['sale.flow.log']
        self.assertEqual(Log.with_user(self.rep).search_count([('order_id', '=', order.id)]), 1)
        self.assertEqual(Log.with_user(self.rep2).search_count([('order_id', '=', order.id)]), 0)
        self.assertEqual(Log.with_user(self.manager).search_count([('order_id', '=', order.id)]), 1)

    # ------------------------------------------------------------------
    # Configured by an admin, without code
    # ------------------------------------------------------------------

    def test_user_roles_on_the_user_form(self):
        user = self.env['res.users'].create({
            'name': 'New Hire', 'login': 'newhire',
            'group_ids': [Command.set([self.env.ref('base.group_user').id])],
        })
        self.assertFalse(user.has_group('sales_team.group_sale_salesman_all_leads'))
        user.sale_flow_role_ids = self.role_admin | self.role_marketing
        self.assertEqual(user.sale_flow_role_ids, self.role_admin | self.role_marketing)
        self.assertIn(user, self.role_admin.user_ids)
        self.assertTrue(user.has_group('sales_team.group_sale_salesman_all_leads'), "The role's access rights")
        user.sale_flow_role_ids = self.role_marketing
        self.assertNotIn(user, self.role_admin.user_ids)
        self.assertIn(user, self.role_marketing.user_ids)

    def test_user_roles_in_the_users_list(self):
        Users = self.env['res.users']
        list_view = self.env.ref('base.view_users_tree')
        arch = Users.get_views([(list_view.id, 'list')])['views']['list']['arch']
        self.assertIn('name="sale_flow_role_ids"', arch, "Beside Odoo's own Role")
        user = Users.create({
            'name': 'New Hire', 'login': 'newhire',
            'group_ids': [Command.set([self.env.ref('base.group_user').id])],
        })
        user.sale_flow_role_ids = self.role_admin | self.role_marketing
        [row] = Users.web_search_read(
            [('id', '=', user.id)], {'sale_flow_role_ids': {'fields': {'display_name': {}}}})['records']
        self.assertEqual(
            sorted(role['display_name'] for role in row['sale_flow_role_ids']),
            sorted((self.role_admin | self.role_marketing).mapped('display_name')))

    def test_admin_adds_a_role_a_step_and_a_button(self):
        credit_role = self.env['sale.flow.role'].create({
            'name': 'Credit Controller',
            'implied_ids': [Command.link(self.env.ref('sales_team.group_sale_salesman_all_leads').id)],
        })
        self.assertTrue(credit_role.group_id, "The role gets its access group")
        credit = self.env['res.users'].create({
            'name': 'Credit', 'login': 'credit', 'email': 'credit@sales.example',
            'group_ids': [Command.set([self.env.ref('base.group_user').id, credit_role.group_id.id])],
        })
        credit_step = self.env['sale.flow.step'].create({
            'flow_id': self.flow.id, 'name': 'Credit Check', 'sequence': 95,
            'responsible': 'role', 'role_id': credit_role.id, 'activity_summary': 'Check the credit limit',
        })
        self._button('tr_generate_so').to_step_id = credit_step
        credit_ok = self.env['sale.flow.transition'].create({
            'flow_id': self.flow.id, 'name': 'Credit OK', 'sequence': 75,
            'from_step_ids': [Command.set(credit_step.ids)],
            'to_step_id': self._step('so_approval').id,
            'role_ids': [Command.set(credit_role.ids)],
        })
        arch = self.env['sale.order'].with_user(self.manager).get_views([(False, 'form')])['views']['form']['arch']
        self.assertIn(f'o_sale_flow_transition_{credit_ok.id}', arch, "The new button is on the quotation form")

        order = self._quotation()
        self._to_po_check(order)
        self._press(order, self.rep, 'tr_go_signal')
        self._press(order, self.admin, 'tr_generate_so')
        self.assertEqual(order.sale_flow_step_id, credit_step)
        self.assertEqual(order.sale_flow_next_user_id, credit, "The role's only user")
        self.assertEqual(self._step_activities(order).user_id, credit)
        with self.assertRaises(UserError, msg="Only the Credit Controller"):
            self._press(order, self.manager, credit_ok)
        self._press(order, credit, credit_ok)
        self.assertEqual(order.sale_flow_step_id, self._step('so_approval'))

        credit_ok_id = credit_ok.id
        credit_ok.unlink()
        arch = self.env['sale.order'].with_user(self.manager).get_views([(False, 'form')])['views']['form']['arch']
        self.assertNotIn(f'o_sale_flow_transition_{credit_ok_id}', arch, "Removed from the form")

    def test_button_condition(self):
        self._button('tr_go_signal').domain = "[('amount_untaxed', '<', 500)]"
        order = self._quotation()  # 10 x 90
        self._to_po_check(order)
        self.assertNotIn(self._button('tr_go_signal'), order.with_user(self.rep).sale_flow_transition_ids)
        with self.assertRaises(UserError):
            self._press(order, self.rep, 'tr_go_signal')
        order.order_line.product_uom_qty = 5
        self.assertIn(self._button('tr_go_signal'), order.with_user(self.rep).sale_flow_transition_ids)

    def test_simple_flow_without_approval_button(self):
        flow = self.env['sale.flow'].create({'name': 'Website Quotes', 'price_approval': False})
        new, checked = self.env['sale.flow.step'].create([
            {'flow_id': flow.id, 'name': 'New', 'sequence': 1, 'responsible': 'salesperson'},
            {'flow_id': flow.id, 'name': 'Checked', 'sequence': 2, 'responsible': 'none', 'allow_send': True},
        ])
        button = self.env['sale.flow.transition'].create({
            'flow_id': flow.id, 'name': 'Checked', 'from_step_ids': [Command.set(new.ids)],
            'to_step_id': checked.id, 'salesperson_allowed': True,
        })
        team = self.env['crm.team'].create({'name': 'Web', 'sale_flow_id': flow.id})
        order = self._quotation(product=self.unlisted, team=team)
        self.assertEqual(order.sale_flow_step_id, new)
        self.assertFalse(order.order_line.sale_flow_price_status, "This flow doesn't check prices")
        self.assertFalse(order.sale_flow_blocks_confirm)
        with self.assertRaises(UserError):
            order.with_user(self.rep).action_quotation_send()
        self._press(order, self.rep, button)
        self.assertTrue(order.sale_flow_can_send)
        order.with_user(self.rep).action_confirm()
        self.assertEqual(order.state, 'sale', "No confirm button in the flow: Confirm as usual")

    def test_flow_setup_is_checked(self):
        other = self.env['sale.flow'].create({'name': 'Other'})
        other_step = self.env['sale.flow.step'].create({'flow_id': other.id, 'name': 'X', 'responsible': 'none'})
        with self.assertRaises(ValidationError, msg="Steps of another flow"):
            self.env['sale.flow.transition'].create({
                'flow_id': self.flow.id, 'name': 'Bad', 'from_step_ids': [Command.set(self._step('codes').ids)],
                'to_step_id': other_step.id, 'salesperson_allowed': True,
            })
        with self.assertRaises(ValidationError, msg="Nobody could use it"):
            self.env['sale.flow.transition'].create({
                'flow_id': self.flow.id, 'name': 'Nobody', 'from_step_ids': [Command.set(self._step('codes').ids)],
                'to_step_id': self._step('pricing').id,
            })
        with self.assertRaises(ValidationError, msg="A role step needs its role"):
            self.env['sale.flow.step'].create({'flow_id': self.flow.id, 'name': 'No role', 'responsible': 'role'})
