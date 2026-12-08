import uuid
from datetime import date
from email.message import EmailMessage

from freezegun import freeze_time

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, TransactionCase, new_test_user, tagged

from odoo.addons.sale_flow.tests.common import ARABIC, activate_language

ALIAS_DOMAIN = 'sales-test.example'


@tagged('post_install', '-at_install')
class TestSaleEmail(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        activate_language(cls.env, ARABIC, ['sale_flow', 'sale_email'])
        ref = cls.env.ref
        cls.role_rep = ref('sale_flow.role_sales_rep')
        cls.role_admin = ref('sale_flow.role_sales_admin')
        cls.role_marketing = ref('sale_flow.role_marketing_manager')
        cls.role_manager = ref('sale_flow.role_sales_manager')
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
        cls.alias_domain = cls.env['mail.alias.domain'].create({'name': ALIAS_DOMAIN})
        cls.env.company.alias_domain_id = cls.alias_domain
        cls.team = cls.env['crm.team'].create({
            'name': 'Email Test Team',
            'sale_flow_id': ref('sale_flow.flow_rfq_to_sale_order').id,
            'sale_flow_role_user_ids': [
                Command.create({'role_id': cls.role_admin.id, 'user_id': cls.admin.id}),
                Command.create({'role_id': cls.role_marketing.id, 'user_id': cls.marketing.id}),
                Command.create({'role_id': cls.role_manager.id, 'user_id': cls.manager.id}),
            ],
        })
        cls.team.sale_email_alias_name = 'sales-test'
        cls.customer = cls.env['res.partner'].create({
            'name': 'Gulf Coatings', 'is_company': True, 'email': 'info@gulfcoatings.example',
            'user_id': cls.rep.id,
        })
        cls.buyer = cls.env['res.partner'].create({
            'name': 'Ahmed Buyer', 'parent_id': cls.customer.id, 'email': 'buyer@gulfcoatings.example',
        })
        cls.other_customer = cls.env['res.partner'].create({
            'name': 'Najd Water', 'is_company': True, 'email': 'procurement@najdwater.example',
            'user_id': cls.rep2.id,
        })
        cls.product = cls.env['product.product'].create({
            'name': 'Solvent X', 'default_code': 'SX-100', 'list_price': 100.0, 'invoice_policy': 'order',
        })
        cls.pricelist = cls.env['product.pricelist'].create({
            'name': 'Email Test Price List',
            'item_ids': [Command.create({
                'applied_on': '0_product_variant', 'product_id': cls.product.id,
                'compute_price': 'fixed', 'fixed_price': 90.0,
            })],
        })

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _type(self, name):
        return self.env.ref(f'sale_email.email_type_{name}')

    def _receive(self, subject, body, email_from='Ahmed Buyer <buyer@gulfcoatings.example>',
                 to=f'sales-test@{ALIAS_DOMAIN}', attachments=(), in_reply_to=None):
        """An email arriving through the mail gateway, as from the incoming mail server."""
        message = EmailMessage()
        message['From'] = email_from
        message['To'] = to
        message['Subject'] = subject
        message['Message-ID'] = f'<{uuid.uuid4()}@mail.example>'
        message['Date'] = 'Sat, 05 Dec 2026 10:00:00 +0000'
        if in_reply_to:
            message['In-Reply-To'] = in_reply_to
            message['References'] = in_reply_to
        message.set_content(body)
        for name, content in attachments:
            message.add_attachment(content, maintype='application', subtype='pdf', filename=name)
        self.env['mail.thread'].message_process(False, message.as_string())
        return self.env['sale.email'].search([('name', '=', subject)], order='id desc', limit=1)

    def _email(self, subject, body='', **values):
        return self.env['sale.email'].create({
            'name': subject, 'body': body, 'email_from': 'buyer@gulfcoatings.example',
            'team_id': self.team.id, **values,
        })

    def _activities(self, email):
        return email.activity_ids.filtered(
            lambda a: a.activity_type_id == self.env.ref('sale_email.mail_act_sale_email')
        )

    def _quotation(self, partner=None, user=None):
        return self.env['sale.order'].create({
            'partner_id': (partner or self.customer).id,
            'team_id': self.team.id,
            'user_id': (user or self.rep).id,
            'pricelist_id': self.pricelist.id,
            'order_line': [Command.create({'product_id': self.product.id, 'product_uom_qty': 10})],
        })

    def _send_wizard(self, records, type_name, user):
        """Send Sales Email from `records`, as `user`, with the type email_type_<type_name>."""
        action = records.with_user(user).action_send_sale_email()
        wizard = Form(self.env['sale.email.send'].with_user(user).with_context(action['context']))
        wizard.type_id = self.env.ref(f'sale_email.email_type_{type_name}')
        return wizard.save()

    def _compose(self, action, user):
        return Form(self.env['mail.compose.message'].with_user(user).with_context(action['context'])).save()

    # ------------------------------------------------------------------
    # Sorting
    # ------------------------------------------------------------------

    def test_sorting_the_customer_email_types(self):
        cases = [
            ("RFQ for Caustic Soda Flakes 25 kg", "Please quote 200 bags.", 'rfq'),
            ("Request for Quotation", "We need your best price for the attached items.", 'rfq'),
            ("Follow up on our quotation request", "", 'quotation_followup'),
            ("Quotation S00042", "Any update on the quotation? We are still waiting.", 'quotation_followup'),
            ("Coating resin specification", "Do you have an alternative grade?", 'inquiry'),
            ("Complaint: damaged drums received", "", 'complaint'),
            ("Please send the SDS of IPA 99%", "", 'sds'),
            ("COA required for batch 2311", "", 'coa'),
            ("TDS of Citric Acid Monohydrate", "", 'tds'),
            ("Delivery status of our PO", "", 'delivery_followup'),
            ("Invoice copy needed", "Please resend the invoice for our records.", 'invoice_followup'),
            ("Payment remittance", "Attached is the proof of the bank transfer.", 'payment'),
            ("GRN approval for delivery note DN-1182", "", 'grn'),
            ("Our National Address and CR certificate", "", 'customer_info'),
            ("طلب عرض سعر", "نرجو تزويدنا بعرض سعر", 'rfq'),
        ]
        for subject, body, expected in cases:
            with self.subTest(subject=subject):
                email = self._email(subject, body)
                self.assertEqual(email.type_id, self._type(expected), email.matched_rule)
                self.assertTrue(email.matched_rule)

    def test_rules_match_whole_words(self):
        email = self._email("Coatings price list", "Our coating line needs a new supplier.")
        self.assertNotEqual(email.type_id, self._type('coa'), "'coa' is not 'coating'")

    def test_unsorted_email_goes_to_the_sales_admin(self):
        email = self._email("Hello", "Hope you are well.")
        self.assertFalse(email.type_id)
        self.assertEqual(email.user_id, self.admin)
        self.assertEqual(self._activities(email).user_id, self.admin)
        self.assertEqual(self._activities(email).summary, "Sort and answer this email")

    def test_rule_changes_and_sort_again(self):
        email = self._email("Halal certificate", "Please send the halal certificate of glycerine.")
        self.assertFalse(email.type_id)
        self._type('coa').rules += "\nhalal certificate"
        email.action_sort_again()
        self.assertEqual(email.type_id, self._type('coa'))
        self.assertIn("halal certificate", email.matched_rule)
        self.assertEqual(email.user_id, self.admin, "COA requests go to the Sales Admin")

    def test_admin_adds_an_email_type(self):
        role = self.env['sale.flow.role'].create({'name': 'Quality Officer'})
        officer = self.env['res.users'].create({
            'name': 'Quality', 'login': 'quality', 'email': 'quality@sales.example',
            'group_ids': [Command.set([self.env.ref('base.group_user').id, role.group_id.id])],
        })
        halal = self.env['sale.email.type'].create({
            'name': 'Request for Halal Certificate', 'direction': 'in', 'sequence': 65,
            'rules': 'halal', 'responsible': 'role', 'role_id': role.id,
            'activity_summary': 'Send the Halal certificate',
        })
        email = self._email("Halal certificate for Glycerine")
        self.assertEqual(email.type_id, halal)
        self.assertEqual(email.user_id, officer, "The role's only user")
        self.assertEqual(self._activities(email).summary, 'Send the Halal certificate')
        with self.assertRaises(ValidationError, msg="A role type needs its role"):
            self.env['sale.email.type'].create({'name': 'X', 'direction': 'in', 'responsible': 'role'})

    # ------------------------------------------------------------------
    # Receiving, assigning, linking
    # ------------------------------------------------------------------

    def _rfq_activity(self, lead):
        return lead.activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref('sale_email.mail_act_sale_email_rfq'))

    def test_rfq_email_to_opportunity_and_quotation(self):
        email = self._receive(
            "RFQ - Solvent X 200 L drums", "Dear Sales Team,\nPlease quote 10 drums.\nRegards,\nAhmed",
            attachments=[('rfq_items.pdf', b'%PDF-1.4 rfq')],
        )
        self.assertTrue(email, "Created through the team's address")
        self.assertEqual(email.team_id, self.team)
        self.assertEqual(email.partner_id, self.buyer)
        self.assertEqual(email.type_id, self._type('rfq'))
        self.assertEqual(email.user_id, self.rep, "Referred to the customer's salesperson")
        self.assertIn(self.rep.partner_id, email.message_partner_ids)
        self.assertEqual(email.message_ids.filtered(lambda m: m.message_type == 'email').attachment_ids.mapped('name'),
                         ['rfq_items.pdf'])
        with self.assertRaises(AccessError, msg="Another rep doesn't see it"):
            email.with_user(self.rep2).check_access('read')

        lead = email.lead_id
        self.assertEqual(lead.type, 'opportunity', "The RFQ creates an opportunity")
        self.assertEqual((lead.partner_id, lead.user_id, lead.team_id), (self.buyer, self.rep, self.team))
        self.assertEqual(lead.stage_id, self.env.ref('crm.stage_lead1'))
        self.assertEqual(lead.stage_id.with_context(lang='en_US').name, "New RFQ")
        self.assertIn('rfq_items.pdf', lead.message_ids.attachment_ids.mapped('name'))
        self.assertTrue(lead.message_ids.filtered(lambda m: 'Please quote 10 drums' in str(m.body)))
        self.assertEqual(self._rfq_activity(lead).user_id, self.rep)
        self.assertEqual(email.state, 'done', "The work goes on in the opportunity")
        self.assertFalse(self._activities(email))
        self.assertEqual(lead.sale_email_count, 1)

        # The salesperson makes the quotation with the opportunity's New Quotation button.
        context = lead.with_user(self.rep).action_new_quotation()['context']
        order = self.env['sale.order'].with_user(self.rep).with_context(context).create({})
        self.assertEqual(order.opportunity_id, lead)
        self.assertEqual((order.partner_id, order.user_id, order.team_id), (self.buyer, self.rep, self.team))
        self.assertEqual(order.sale_flow_step_id, self.env.ref('sale_flow.step_codes'), "The sales flow starts")
        self.assertEqual(order.sale_flow_next_user_id, self.rep)
        self.assertIn('rfq_items.pdf', order.message_ids.attachment_ids.mapped('name'), "The RFQ's files, for pricing")
        self.assertEqual(len(order.message_ids.filtered(lambda m: 'Please quote 10 drums' in str(m.body))), 1,
                         "The RFQ is logged once on its quotation")
        self.assertEqual(email.order_id, order)
        self.assertEqual(order.sale_email_count, 1)
        self.assertFalse(self._rfq_activity(lead), "The quotation is made")
        self.assertEqual(lead.stage_id, self.env.ref('crm.stage_lead2'), "Quotation in Preparation")

        # The opportunity follows the quotation's steps, up to Won.
        for step, stage in [
            ('step_sent', 'crm.stage_lead3'),
            ('step_po_check', 'sale_flow.crm_stage_po_received'),
            ('step_approved', 'crm.stage_lead4'),
        ]:
            order._sale_flow_move(self.env.ref(f'sale_flow.{step}'), description="Test")
            self.assertEqual(lead.stage_id, self.env.ref(stage), step)
        self.assertEqual(lead.won_status, 'won')

        # The customer's reply to the RFQ is logged on the opportunity.
        message_id = email.message_ids.filtered(lambda m: m.message_type == 'email')[:1].message_id
        self._receive("Re: RFQ - Solvent X 200 L drums", "Any news on our RFQ?", in_reply_to=message_id)
        self.assertIn("Any news on our RFQ?", str(lead.message_ids[:1].body))

    def test_deadlines_where_the_user_is(self):
        """Emails arrive in a scheduled job that runs in UTC: their activities are due
        today where the person who handles them is."""
        self.env.user.tz = 'UTC'
        self.rep.tz = 'Asia/Riyadh'
        riyadh_today = date(2026, 12, 8)
        with freeze_time('2026-12-07 22:30:00'):  # 01:30 on 8 December in Riyadh
            lead = self._receive("RFQ - Solvent X 200 L drums", "Please quote 10 drums.").lead_id
            email = self._receive("Coating resin specification", "Do you have an alternative grade?")
            order = self._quotation()
        self.assertEqual(self._rfq_activity(lead).date_deadline, riyadh_today)
        self.assertEqual(email.user_id, self.rep)
        self.assertEqual(self._activities(email).date_deadline, riyadh_today)
        self.assertEqual(order.activity_ids.user_id, self.rep)
        self.assertEqual(order.activity_ids.date_deadline, riyadh_today)

    def test_unknown_sender_rfq(self):
        email = self._receive("Request for quotation", "Please quote.", email_from='Sara Ali <new@prospect.example>')
        self.assertFalse(email.partner_id)
        self.assertEqual(email.user_id, self.admin, "No salesperson: the Sales Admin refers it")
        lead = email.lead_id
        self.assertFalse(lead.partner_id, "A new customer: created when the quotation is made")
        self.assertEqual((lead.contact_name, lead.email_from), ('Sara Ali', 'new@prospect.example'))
        self.assertEqual(self._rfq_activity(lead).user_id, self.admin)
        lead.with_user(self.admin).user_id = self.rep2
        self.assertEqual(self._rfq_activity(lead).user_id, self.rep2, "Referred: the RFQ goes with the opportunity")

        email = self._receive("Any update on the quotation?", "Still waiting.", email_from='new@prospect.example')
        self.assertEqual(email.lead_id, lead, "The sender's open opportunity, while they aren't a customer yet")
        self.assertEqual(email.user_id, self.rep2, "With the salesperson the RFQ was referred to")

        email = self._receive("Coating resin specification", "Do you have an alternative grade?",
                              email_from='new@prospect.example')
        self.assertEqual(email.type_id, self._type('inquiry'))
        self.assertFalse(email.lead_id, "Only RFQs create opportunities")
        self.assertEqual(email.user_id, self.admin)
        email.with_user(self.admin).partner_id = self.other_customer
        self.assertEqual(email.user_id, self.rep2, "Now the customer's salesperson")
        self.assertEqual(self._activities(email).user_id, self.rep2)

        self._type('payment').role_id = False
        email = self._receive("Payment remittance", "Transfer attached.", email_from='new@prospect.example')
        self.assertEqual(email.type_id, self._type('payment'))
        self.assertEqual(email.user_id, self.admin, "No salesperson, no role: the team's role for unsorted emails")

    def test_links_to_quotation_and_invoice(self):
        order = self._quotation()
        order.client_order_ref = 'PO-GC-7781'
        email = self._email("Delivery status of our PO-GC-7781")
        self.assertEqual(email.order_id, order, "Found by the customer's PO number")
        self.assertEqual(email.user_id, self.admin, "Deliveries are followed by the Sales Admin")
        other = self._quotation(partner=self.other_customer, user=self.rep2)
        email = self._email(f"Delivery status of {other.name}")
        self.assertFalse(email.order_id, "Another customer's order isn't linked")

        if not self.env['account.journal'].search([('type', '=', 'sale'), ('company_id', '=', self.env.company.id)]):
            self.skipTest("No sales journal to post an invoice")
        order.with_context(sale_flow_skip=True).action_confirm()
        invoice = order._create_invoices()
        invoice.action_post()
        email = self._email(f"Invoice copy for {invoice.name}", "Please resend the invoice.")
        self.assertEqual(email.type_id, self._type('invoice_followup'))
        self.assertEqual(email.invoice_id, invoice)
        self.assertEqual(email.order_id, order, "The invoice's order")
        self.assertEqual(invoice.sale_email_count, 1)

    def test_emails_in_the_history_of_their_quotation(self):
        """The quotation's chatter logs the customer's emails about it and their replies,
        as internal notes."""
        order = self._quotation()
        order.client_order_ref = 'PO-GC-7790'
        email = self._receive("Any update on PO-GC-7790?", "When will it be delivered?")
        self.assertEqual(email.order_id, order)
        note = order.message_ids[:1]
        self.assertEqual(note.subtype_id, self.env.ref('mail.mt_note'), "Internal: the customer gets nothing")
        self.assertEqual(note.author_id, self.buyer)
        self.assertIn("When will it be delivered?", str(note.body))
        self.assertRegex(str(note.body), rf"data-oe-model=.sale\.email. data-oe-id=.{email.id}.",
                         "A link to the customer email")
        self.assertFalse(self.env['mail.notification'].search([('mail_message_id', '=', note.id)]))

        message_id = email.message_ids.filtered(lambda m: m.message_type == 'email')[:1].message_id
        self._receive("Re: Any update on PO-GC-7790?", "Please also send the COA.", in_reply_to=message_id)
        self.assertIn("Please also send the COA.", str(order.message_ids[:1].body), "The customer's reply too")

        email = self._email("Question", "What is the shelf life?")
        count = len(order.message_ids)
        email.with_user(self.rep).order_id = order
        self.assertEqual(len(order.message_ids), count + 1, "Linked by hand")
        self.assertIn("What is the shelf life?", str(order.message_ids[:1].body))
        email.with_user(self.rep).write({'order_id': order.id, 'name': 'Question on shelf life'})
        self.assertEqual(len(order.message_ids), count + 1, "Logged once")

    def test_email_without_a_team(self):
        """Created by an incoming mail server, not a team address: the salesperson's team."""
        self.team.member_ids = self.rep
        email = self.env['sale.email'].create({
            'name': 'Complaint: wrong item delivered', 'email_from': 'buyer@gulfcoatings.example',
        })
        self.assertEqual(email.team_id, self.team)
        self.assertEqual(email.user_id, self.rep)

    def test_email_entered_by_hand(self):
        """The form sends empty values for a new record: they are filled like for a received email."""
        with Form(self.env['sale.email'].with_user(self.admin)) as form:
            form.name = 'Please send the COA'
            form.email_from = 'buyer@gulfcoatings.example'
            form.team_id = self.team
        email = form.record
        self.assertEqual(email.partner_id, self.buyer)
        self.assertEqual(email.type_id, self._type('coa'))
        self.assertEqual(email.user_id, self.admin)
        self.assertEqual(len(self._activities(email)), 1)
        email.with_user(self.admin).action_reopen()
        self.assertEqual(len(self._activities(email)), 1, "Reopening an open email plans nothing more")

    def test_forwarded_by_a_colleague(self):
        email = self._receive(
            "Fwd: Please send the COA",
            "FYI\n\n---------- Forwarded message ---------\nFrom: Ahmed Buyer <buyer@gulfcoatings.example>\n"
            "Subject: Please send the COA\n\nPlease send the COA of batch 2311.",
            email_from='Salesadmin <salesadmin@sales.example>',
        )
        self.assertEqual(email.partner_id, self.buyer, "The forwarded email's sender")
        self.assertEqual(email.email_from, 'buyer@gulfcoatings.example')
        self.assertEqual(email.type_id, self._type('coa'))

    def test_customer_reply_reopens(self):
        email = self._receive("Please send the SDS of Solvent X", "Thanks")
        email.with_user(self.admin).action_done()
        self.assertEqual(email.state, 'done')
        message_id = email.message_ids.filtered(lambda m: m.message_type == 'email')[:1].message_id
        self._receive("Re: Please send the SDS of Solvent X", "Also the TDS please.", in_reply_to=message_id)
        self.assertEqual(self.env['sale.email'].search_count([('name', 'ilike', 'SDS of Solvent X')]), 1,
                         "The reply is added to the same email")
        self.assertEqual(email.state, 'open')
        self.assertEqual(self._activities(email).user_id, self.admin)

        email.with_user(self.admin).action_done()
        self._receive("Re: Please send the SDS of Solvent X", "Sent, see attached.",
                      email_from='Salesadmin <salesadmin@sales.example>', in_reply_to=message_id)
        self.assertEqual(email.state, 'done', "A colleague's reply doesn't reopen it")

    def test_type_changed_by_hand(self):
        email = self._email("Question", "What is the shelf life?")
        self.assertEqual(email.user_id, self.admin)
        email.with_user(self.admin).type_id = self._type('complaint')
        self.assertEqual(email.user_id, self.rep, "Complaints go to the customer's salesperson")
        self.assertFalse(email.matched_rule)
        self.assertEqual(self._activities(email).user_id, self.rep)
        self.assertEqual(len(self._activities(email)), 1)
        self.assertIn(self.manager.partner_id, email.message_partner_ids, "The Sales Manager is told of complaints")

    def test_rep_sees_emails_of_their_customers(self):
        email = self._email("Please send the SDS")
        self.assertEqual(email.user_id, self.admin)
        email.with_user(self.rep).check_access('read')  # their customer
        with self.assertRaises(AccessError):
            email.with_user(self.rep2).check_access('read')
        self.assertEqual(self.customer.with_user(self.rep).sale_email_count, 1)

    def test_team_address(self):
        alias = self.team.sale_email_alias_id
        self.assertEqual(alias.alias_name, 'sales-test')
        self.assertEqual(alias.alias_model_id.model, 'sale.email')
        self.assertEqual(alias.alias_domain_id, self.alias_domain)
        self.assertIn(f"'team_id': {self.team.id}", alias.alias_defaults)
        self.team.sale_email_alias_name = 'sales-gc'
        self.assertEqual(alias.alias_full_name, f'sales-gc@{ALIAS_DOMAIN}')
        team_id = self.team.id
        self.team.unlink()
        self.assertFalse(alias.exists(), f"Removed with team {team_id}")

    def test_mailboxes(self):
        """Customer Emails has a mailbox per customer email type, with its emails to do
        and done; Sent Emails has one per type of email we send."""
        self._email("Please send the SDS of IPA 99%")
        self._email("Please send the SDS of Solvent X").action_done()
        self._email("COA required for batch 2311")
        incoming = self.env['sale.email.type'].search([('direction', '=', 'in')])
        self.assertEqual(len(incoming), 12)
        mailboxes = self.env['sale.email'].with_user(self.rep).search_panel_select_range(
            'type_id', enable_counters=True, expand=True, search_domain=[('team_id', '=', self.team.id)],
        )['values']
        self.assertEqual([box['id'] for box in mailboxes], incoming.ids, "All 12, empty ones too, in order")
        counts = {box['id']: box['__count'] for box in mailboxes}
        self.assertEqual(counts[self._type('sds').id], 2, "To do and done: the mailbox keeps its history")
        self.assertEqual(counts[self._type('coa').id], 1)
        self.assertEqual(counts[self._type('rfq').id], 0)
        self.assertEqual(
            self._type('sds').action_view_sale_emails()['context']['searchpanel_default_type_id'],
            self._type('sds').id, "A type's Emails button opens its mailbox",
        )

        order = self._quotation()
        composer = self._compose(self._send_wizard(order, 'out_clarification', self.rep).action_write(), self.rep)
        composer.action_send_mail()
        outgoing = self.env['sale.email.type'].search([('direction', '=', 'out')])
        self.assertEqual(len(outgoing), 18, "Announcements and Personnel Matters aren't sales emails")
        mailboxes = self.env['mail.message'].with_user(self.rep).search_panel_select_range(
            'sale_email_type_id', enable_counters=True, expand=True,
            search_domain=[('model', '=', 'sale.order'), ('res_id', '=', order.id)],
        )['values']
        self.assertEqual([box['id'] for box in mailboxes], outgoing.ids)
        counts = {box['id']: box['__count'] for box in mailboxes}
        self.assertEqual(counts[self.env.ref('sale_email.email_type_out_clarification').id], 1)
        self.assertEqual(sum(counts.values()), 1)

    # ------------------------------------------------------------------
    # Our emails
    # ------------------------------------------------------------------

    def test_email_to_the_customer_from_a_quotation(self):
        order = self._quotation()
        wizard = self._send_wizard(order, 'out_clarification', self.rep)
        action = wizard.action_write()
        self.assertEqual(action['res_model'], 'mail.compose.message')
        composer = self._compose(action, self.rep)
        self.assertIn('your RFQ', composer.subject)
        self.assertEqual(composer.partner_ids, self.customer)
        composer.action_send_mail()
        message = order.message_ids[:1]
        self.assertEqual(message.sale_email_type_id, self.env.ref('sale_email.email_type_out_clarification'))
        self.assertEqual(order.sale_flow_step_id, self.env.ref('sale_flow.step_codes'), "Not a flow move")

    def test_flow_po_clarification_is_typed(self):
        order = self._quotation()
        order.client_order_ref = 'PO-1'
        order.sale_flow_step_id = self.env.ref('sale_flow.step_po_check')
        action = order.with_user(self.rep).with_context(
            sale_flow_transition_id=self.env.ref('sale_flow.tr_po_clarify').id,
        ).action_sale_flow_transition()
        composer = self._compose(action, self.rep)
        self.assertIn('your PO PO-1', composer.subject)
        composer.action_send_mail()
        self.assertEqual(order.sale_flow_step_id, self.env.ref('sale_flow.step_po_clarify'))
        email = order.message_ids.filtered(lambda m: 'PO-1' in (m.subject or ''))
        self.assertEqual(len(email), 1)
        self.assertEqual(email.sale_email_type_id, self.env.ref('sale_email.email_type_out_clarification'),
                         "Typed by its template")

    def test_sending_quotation_uses_the_send_button(self):
        order = self._quotation()
        wizard = self._send_wizard(order, 'out_quotation', self.rep)
        with self.assertRaises(UserError, msg="Not at a step where the quotation is emailed"):
            wizard.action_write()
        order.sale_flow_step_id = self.env.ref('sale_flow.step_ready')
        action = wizard.action_write()
        composer = self._compose(action, self.rep)
        self.assertEqual(composer.partner_cc_ids, self.admin.partner_id, "The Sales Admin gets a copy")
        composer.action_send_mail()
        self.assertEqual(order.sale_flow_step_id, self.env.ref('sale_flow.step_sent'))
        self.assertEqual(order.message_ids.filtered('sale_email_type_id')[:1].sale_email_type_id,
                         self.env.ref('sale_email.email_type_out_quotation'))

    def test_po_for_processing_to_the_sales_admin(self):
        order = self._quotation()
        order.client_order_ref = 'PO-GC-9001'
        po = self.env['ir.attachment'].create({
            'name': 'PO-GC-9001.pdf', 'raw': b'%PDF-1.4 po', 'res_model': 'sale.order', 'res_id': order.id,
        })
        order.sale_flow_po_attachment_ids = po
        order.message_subscribe(partner_ids=self.customer.ids)
        wizard = self._send_wizard(order, 'out_po_processing', self.rep)
        self.assertEqual(wizard.user_ids, self.admin, "The team's Sales Admin")
        self.assertIn('PO-GC-9001', wizard.subject)
        self.assertEqual(wizard.attachment_ids, po)
        wizard.action_send()
        message = order.message_ids[:1]
        self.assertEqual(message.subtype_id, self.env.ref('mail.mt_note'), "Internal: the customer never sees it")
        self.assertEqual(message.partner_ids, self.admin.partner_id)
        self.assertEqual(message.attachment_ids, po)
        self.assertEqual(message.sale_email_type_id, self.env.ref('sale_email.email_type_out_po_processing'))
        notified = self.env['mail.notification'].search([('mail_message_id', '=', message.id)]).res_partner_id
        self.assertEqual(notified, self.admin.partner_id, "Only the Sales Admin, not the customer following the quotation")

    def test_complaint_submitted_from_the_customer_email(self):
        email = self._receive("Complaint: leaking drums", "Two drums of SX-100 were leaking.",
                              attachments=[('photo.pdf', b'%PDF-1.4 photo')])
        wizard = self._send_wizard(email, 'out_complaint', self.rep)
        self.assertEqual(wizard.user_ids, self.manager)
        self.assertIn('leaking drums', wizard.subject)
        self.assertEqual(wizard.attachment_ids.mapped('name'), ['photo.pdf'])
        self.assertIn('Two drums of SX-100 were leaking.', wizard.body)
        wizard.action_send()
        self.assertEqual(email.message_ids[:1].sale_email_type_id,
                         self.env.ref('sale_email.email_type_out_complaint'))

    def test_customer_and_invoice_emails(self):
        wizard = self._send_wizard(self.customer, 'out_meeting', self.rep)
        action = wizard.action_write()
        composer = self._compose(action, self.rep)
        self.assertIn('Meeting request', composer.subject)
        self.assertEqual(composer.partner_ids, self.customer)

        both = self.customer | self.other_customer
        wizard = self._send_wizard(both, 'out_email_followup', self.rep)
        action = wizard.action_write()
        self.assertEqual(action['context']['default_composition_mode'], 'mass_mail', "One email per customer")

        wizard = self._send_wizard(both, 'out_visit_report', self.rep)
        with self.assertRaises(UserError, msg="Internal emails from one record at a time"):
            wizard.action_send()

    def _invoice(self):
        if not self.env['account.journal'].search([('type', '=', 'sale'), ('company_id', '=', self.env.company.id)]):
            self.skipTest("No sales journal to post an invoice")
        order = self._quotation()
        order.with_context(sale_flow_skip=True).action_confirm()
        invoice = order._create_invoices()
        invoice.action_post()
        return invoice

    def test_credit_note_request_to_the_approver(self):
        invoice = self._invoice()
        self.manager.lang = ARABIC
        wizard = self._send_wizard(invoice, 'out_cn_request', self.admin)
        self.assertEqual(wizard.user_ids, self.manager, "The approver: the team's Sales Manager")
        self.assertIn('Please approve a credit note', wizard.body)
        wizard.action_send()
        self.assertEqual(invoice.message_ids[:1].partner_ids, self.manager.partner_id)
        activity = invoice.activity_ids
        self.assertEqual(activity.user_id, self.manager)
        self.assertEqual(activity.summary, 'اعتماد الإشعار الدائن', "In the approver's language")
        self.assertEqual(activity.date_deadline, self.manager._sale_flow_today())

    def test_credit_note_approvers_are_set_on_the_email_type(self):
        """Who approves credit notes is set by a Sales administrator on the email type:
        roles and people, one or several."""
        cn = self._type('out_cn_request')
        with self.assertRaises(AccessError, msg="Sales users can't change who approves"):
            cn.with_user(self.rep).write({'recipient_user_ids': [Command.set(self.marketing.ids)]})
        sales_administrator = new_test_user(
            self.env, 'sale_email_administrator', groups='sales_team.group_sale_manager',
        )
        cn = cn.with_user(sales_administrator)
        invoice = self._invoice()

        cn.write({'recipient_role_ids': [Command.clear()], 'recipient_user_ids': [Command.set(self.marketing.ids)]})
        wizard = self._send_wizard(invoice, 'out_cn_request', self.admin)
        self.assertEqual(wizard.user_ids, self.marketing, "One person")

        cn.write({'recipient_user_ids': [Command.set((self.marketing | self.manager).ids)]})
        wizard = self._send_wizard(invoice, 'out_cn_request', self.admin)
        self.assertEqual(wizard.user_ids, self.marketing | self.manager, "Several people")

        cn.write({'recipient_role_ids': [Command.set(self.role_manager.ids)]})
        wizard = self._send_wizard(invoice, 'out_cn_request', self.admin)
        self.assertEqual(wizard.user_ids, self.marketing | self.manager, "A role and people: each once")
        wizard.action_send()
        self.assertEqual(invoice.message_ids[:1].partner_ids, (self.marketing | self.manager).partner_id)
        self.assertEqual(invoice.activity_ids.user_id, self.marketing | self.manager, "An activity for each")
        self.assertEqual(set(invoice.activity_ids.mapped('summary')), {'Approve the credit note'})

    def test_request_for_ordering_recipients_are_set_on_the_email_type(self):
        """Who gets Request for Ordering is set like every email to colleagues: roles and
        people, by a Sales administrator. Until then, the sender chooses."""
        order = self._quotation()
        wizard = self._send_wizard(order, 'out_ordering', self.admin)
        self.assertFalse(wizard.user_ids, "No one to start with")
        with self.assertRaises(UserError, msg="Someone must get it"):
            wizard.action_send()
        wizard.user_ids = self.marketing
        wizard.action_send()
        self.assertEqual(order.message_ids[:1].partner_ids, self.marketing.partner_id, "The sender chose")

        # A new role with its people, then the role and a person on the email type.
        purchasing = self.env['sale.flow.role'].create({'name': 'Purchasing', 'user_ids': [Command.set(self.rep2.ids)]})
        sales_administrator = new_test_user(
            self.env, 'sale_email_administrator', groups='sales_team.group_sale_manager',
        )
        self._type('out_ordering').with_user(sales_administrator).write({
            'recipient_role_ids': [Command.set(purchasing.ids)],
            'recipient_user_ids': [Command.set(self.manager.ids)],
        })
        wizard = self._send_wizard(order, 'out_ordering', self.admin)
        self.assertEqual(wizard.user_ids, self.rep2 | self.manager)
        wizard.action_send()
        self.assertEqual(order.message_ids[:1].partner_ids, (self.rep2 | self.manager).partner_id)

    # ------------------------------------------------------------------
    # Follow-ups
    # ------------------------------------------------------------------

    def test_followup_on_the_customers_open_opportunity(self):
        """A follow-up for a quotation that names no quotation is logged on the customer's
        open opportunity, and on its quotation once it is made."""
        lead = self._receive("RFQ - Solvent X 200 L drums", "Please quote 10 drums.").lead_id
        email = self._receive("Any update on the quotation?", "We are still waiting for it.")
        self.assertEqual(email.type_id, self._type('quotation_followup'))
        self.assertEqual(email.lead_id, lead, "The customer's only open opportunity")
        self.assertFalse(email.order_id, "No quotation yet")
        self.assertEqual(email.user_id, self.rep)
        self.assertIn("We are still waiting for it.", str(lead.message_ids[:1].body), "Logged on the opportunity")
        self.assertEqual(lead.sale_email_count, 2)

        # The quotation is made from the opportunity: the next follow-up is logged on both.
        context = lead.with_user(self.rep).action_new_quotation()['context']
        order = self.env['sale.order'].with_user(self.rep).with_context(context).create({})
        self.assertEqual(email.order_id, order, "The opportunity's emails go to its quotation")
        email = self._receive("Reminder: your quotation", "Any news?")
        self.assertEqual((email.lead_id, email.order_id), (lead, order))
        self.assertIn("Any news?", str(order.message_ids[:1].body), "Logged on the quotation")

        # Several open opportunities: the one named in the subject, or none.
        other = self._receive("RFQ for epoxy resin", "Please quote 5 bags.").lead_id
        self.assertTrue(other and other != lead)
        unclear = self._receive("Follow up on the quotation", "Where is our quotation?")
        self.assertFalse(unclear.lead_id, "Two open opportunities: not clear which one")
        email = self._receive("Follow up on the quotation: RFQ for epoxy resin", "Any update?")
        self.assertEqual(email.lead_id, other, "Named in the subject")

        # The handler chooses it on the email: logged there then.
        unclear.with_user(self.rep).lead_id = other
        self.assertIn("Where is our quotation?", str(other.message_ids[:1].body))

        # A lost opportunity isn't open: the one that is left.
        other.action_set_lost()
        email = self._receive("Follow up on the quotation", "Is there any progress?")
        self.assertEqual((email.lead_id, email.order_id), (lead, order))

        # Only the types that follow up an opportunity, also when sorted by hand.
        email = self._receive("Coating resin specification", "Do you have an alternative grade?")
        self.assertFalse(email.lead_id)
        email.with_user(self.rep).type_id = self._type('quotation_followup')
        self.assertEqual((email.lead_id, email.order_id), (lead, order))
        self.assertTrue(lead.message_ids.filtered(lambda m: 'alternative grade' in str(m.body)))

        email = self._email("Call notes 2026-12", lead_id=other.id)
        self.assertEqual(email.lead_id, other, "A link chosen by hand stays")

    def _customer_files(self, customer=None):
        return self.env['ir.attachment'].search([
            ('res_model', '=', 'res.partner'), ('res_id', '=', (customer or self.customer).id),
        ]).mapped('name')

    def test_customer_information_kept_on_the_customer(self):
        """The Certificate of Registration and the National Address that a customer sends
        are kept on the customer's record, with the email."""
        email = self._receive(
            "Our National Address and CR certificate", "Please update your records.",
            attachments=[('cr_certificate.pdf', b'%PDF-1.4 cr')],
        )
        self.assertEqual(email.type_id, self._type('customer_info'))
        self.assertEqual(self._activities(email).user_id, self.admin)
        self.assertEqual(self._activities(email).summary, "Update the customer's information")
        self.assertEqual(self._customer_files(), ['cr_certificate.pdf'], "On the company")
        self.assertFalse(self._customer_files(self.buyer), "Not on its contact, who sent it")
        note = self.customer.message_ids[:1]
        self.assertIn("Please update your records.", str(note.body))
        self.assertEqual(note.subtype_id, self.env.ref('mail.mt_note'), "An internal note: nothing is sent")

        # The customer's reply with another file is kept too. A colleague's reply isn't.
        message_id = email.message_ids.filtered(lambda m: m.message_type == 'email')[:1].message_id
        self._receive("Re: Our National Address and CR certificate", "The address proof is attached.",
                      attachments=[('national_address.pdf', b'%PDF-1.4 address')], in_reply_to=message_id)
        self.assertEqual(sorted(self._customer_files()), ['cr_certificate.pdf', 'national_address.pdf'])
        self._receive("Re: Our National Address and CR certificate", "Recorded, thank you.",
                      email_from='Salesadmin <salesadmin@sales.example>',
                      attachments=[('internal.pdf', b'%PDF-1.4 internal')], in_reply_to=message_id)
        self.assertNotIn('internal.pdf', self._customer_files())

        # Only the types kept on the customer, also when sorted by hand.
        email = self._receive("Please send the SDS of Solvent X", "Our form is attached.",
                              attachments=[('form.pdf', b'%PDF-1.4 form')])
        self.assertNotIn('form.pdf', self._customer_files())
        email.with_user(self.admin).type_id = self._type('customer_info')
        self.assertIn('form.pdf', self._customer_files(), "Kept then, with its files")

        # An unknown sender: kept once their customer is chosen.
        email = self._receive("Vendor registration form", "Attached.", email_from='New Buyer <new@prospect.example>',
                              attachments=[('registration.pdf', b'%PDF-1.4 registration')])
        self.assertEqual(email.type_id, self._type('customer_info'))
        self.assertFalse(email.partner_id)
        email.with_user(self.admin).partner_id = self.other_customer
        self.assertEqual(self._customer_files(self.other_customer), ['registration.pdf'])

        email = self._email("Our new address", "Building 12, Riyadh", type_id=self._type('customer_info').id)
        self.assertIn("Building 12, Riyadh", str(self.customer.message_ids[:1].body), "Entered by hand")

    def test_followups_scheduled_as_activities(self):
        """Follow-up on Email Response and Follow-up on Collection are scheduled as
        activities, which offer their email when they are due."""
        followup = self.env.ref('sale_email.mail_act_email_followup')
        template = self.env.ref('sale_email.mail_template_email_followup')
        self.assertEqual((followup.res_model, followup.mail_template_ids), ('res.partner', template))
        with freeze_time('2026-12-08 08:00:00'):
            activity = self.env['mail.activity'].with_user(self.rep).create({
                'activity_type_id': followup.id,
                'res_model_id': self.env['ir.model']._get_id('res.partner'),
                'res_id': self.customer.id,
            })
        self.assertEqual(activity.date_deadline, date(2026, 12, 11), "Due after the type's delay")
        self.assertEqual(activity.user_id, self.rep)
        self.assertEqual(activity.mail_template_ids, template, "The activity offers the email")

        # Sent from the activity, in one click: complete as it is, and in Sent Emails by type.
        self.customer.with_user(self.rep).activity_send_mail(template.id)
        message = self.customer.message_ids[:1]
        self.assertEqual(message.sale_email_type_id, self._type('out_email_followup'))
        self.assertEqual(message.partner_ids, self.customer, "To the customer")
        self.assertIn('I am following up on my earlier email', str(message.body))
        self.assertNotIn('[', str(message.body), "No blanks to fill in")

        collection = self.env.ref('sale_email.mail_act_collection_followup')
        template = self.env.ref('sale_email.mail_template_collection_followup')
        self.assertEqual(
            (collection.res_model, collection.delay_count, collection.delay_unit, collection.mail_template_ids),
            ('account.move', 7, 'days', template),
        )
        invoice = self._invoice()
        # Without the invoice PDF: a test renders it as text, which the invoice's chatter refuses.
        template.report_template_ids = False
        invoice.with_user(self.admin).activity_send_mail(template.id)
        message = invoice.message_ids[:1]
        self.assertEqual(message.sale_email_type_id, self._type('out_collection'))
        self.assertEqual(message.partner_ids, invoice.partner_id, "To the invoice's customer")

    def test_announcements_and_personnel_matters_outside_sales_emails(self):
        channel = self.env.ref('sale_email.channel_sales_announcements')
        members = channel.channel_member_ids.partner_id
        for user in self.rep | self.admin | self.marketing | self.manager:
            self.assertIn(user.partner_id, members, "Every sales user is in the channel")
        newcomer = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'New Rep', 'login': 'newrep', 'group_ids': [Command.set([self.role_rep.group_id.id])],
        })
        self.assertIn(newcomer.partner_id, channel.channel_member_ids.partner_id, "New sales users join it")
        outgoing = self.env['sale.email.type'].with_context(lang='en_US').search([('direction', '=', 'out')])
        self.assertEqual(len(outgoing), 18)
        self.assertFalse({'Announcement', 'Personnel Matters'} & set(outgoing.mapped('name')))

    def test_outgoing_type_setup_is_checked(self):
        with self.assertRaises(ValidationError, msg="A template is needed"):
            self.env['sale.email.type'].create({'name': 'X', 'direction': 'out', 'res_model': 'sale.order'})
        with self.assertRaises(ValidationError, msg="A template of the same document"):
            self.env['sale.email.type'].create({
                'name': 'X', 'direction': 'out', 'res_model': 'res.partner',
                'template_id': self.env.ref('sale_email.mail_template_po_processing').id,
            })
        with self.assertRaises(ValidationError, msg="The Send button is for quotations"):
            self.env['sale.email.type'].create({
                'name': 'X', 'direction': 'out', 'res_model': 'res.partner', 'use_send_button': True,
            })
