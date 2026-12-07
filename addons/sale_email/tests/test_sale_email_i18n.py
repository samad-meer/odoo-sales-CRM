from odoo.exceptions import UserError
from odoo.tests import Form, TransactionCase, new_test_user, tagged

from odoo.addons.sale_flow.tests.common import ARABIC, activate_language, untranslated_texts

# Records an admin may rename in the database: their texts aren't checked against ar.po.
DATA_MODELS = {'sale.email.type', 'mail.template', 'mail.activity.type', 'discuss.channel'}


@tagged('post_install', '-at_install')
class TestSaleEmailArabic(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        activate_language(cls.env, ARABIC, ['sale_flow', 'sale_email'])
        cls.ar = cls.env(context=dict(cls.env.context, lang=ARABIC))
        cls.rep = new_test_user(
            cls.env, 'sale_email_lang_rep', groups='sales_team.group_sale_salesman', email='rep@sales.example',
        )
        cls.arabic_customer = cls.env['res.partner'].create({
            'name': 'Najd Water', 'email': 'buyer@najdwater.example', 'lang': ARABIC,
        })
        cls.english_customer = cls.env['res.partner'].create({
            'name': 'Gulf Coatings', 'email': 'buyer@gulfcoatings.example', 'lang': 'en_US',
        })

    def test_screens_in_arabic(self):
        ref = self.ar.ref
        self.assertEqual(ref('sale_email.email_type_sds').name, 'طلب صحيفة بيانات السلامة (SDS)')
        self.assertEqual(ref('sale_email.menu_sale_email_root').name, 'رسائل البريد')
        fields = self.ar['sale.email'].fields_get(['type_id', 'state', 'lead_id'])
        self.assertEqual(fields['type_id']['string'], 'النوع')
        self.assertEqual(fields['lead_id']['string'], 'الفرصة')
        self.assertEqual(dict(fields['state']['selection'])['open'], 'للإنجاز')
        arch = self.ar['sale.email'].get_views([(False, 'form')])['views']['form']['arch']
        self.assertIn('إرسال بريد المبيعات', arch)
        with self.assertRaisesRegex(UserError, 'اختر سجلًا أولًا'):
            self.ar['sale.email.send']._sale_email_open_action(self.ar['sale.email'])

        self.assertEqual(self.env.ref('sale_email.email_type_sds').name, 'Request for SDS', "English stays English")

    def test_customer_emails_in_their_language(self):
        template = self.env.ref('sale_email.mail_template_email_followup')
        customers = self.arabic_customer | self.english_customer
        subjects = template._render_field('subject', customers.ids, compute_lang=True)
        bodies = template._render_field('body_html', customers.ids, compute_lang=True)
        self.assertEqual(subjects[self.arabic_customer.id], 'متابعة رسالتنا')
        self.assertIn('dir="rtl"', bodies[self.arabic_customer.id])
        self.assertIn('Najd Water', bodies[self.arabic_customer.id])
        self.assertEqual(subjects[self.english_customer.id], 'Following up on our email')
        self.assertNotIn('dir="rtl"', bodies[self.english_customer.id])

    def test_emails_to_colleagues_in_the_senders_language(self):
        order = self.env['sale.order'].create({
            'partner_id': self.english_customer.id, 'user_id': self.rep.id, 'client_order_ref': 'PO-77',
        })
        for lang, subject in [(ARABIC, 'أمر شراء للتنفيذ: PO-77'), ('en_US', 'PO for processing: PO-77')]:
            wizard = Form(self.env['sale.email.send'].with_user(self.rep).with_context(
                lang=lang, default_res_model='sale.order', default_res_ids=order.ids,
            ))
            wizard.type_id = self.env.ref('sale_email.email_type_out_po_processing')
            self.assertTrue(wizard.subject.startswith(subject), wizard.subject)

    def test_every_text_has_its_arabic(self):
        missing = untranslated_texts(self.env, 'sale_email', 'ar', DATA_MODELS)
        self.assertFalse(missing, "Texts without Arabic: export the .pot and translate them in i18n/ar.po")
