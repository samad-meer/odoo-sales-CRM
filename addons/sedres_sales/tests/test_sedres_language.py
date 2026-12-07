import polib

from odoo.exceptions import UserError
from odoo.tests import Form, TransactionCase, new_test_user, tagged
from odoo.tools.misc import file_path
from odoo.tools.translate import TranslationModuleReader

ARABIC = 'ar_001'
# Records an admin may rename in the database: their texts aren't checked against ar.po.
DATA_MODELS = {
    'sedres.flow', 'sedres.flow.step', 'sedres.flow.transition', 'sedres.role',
    'sedres.email.type', 'mail.template', 'mail.activity.type',
}


@tagged('post_install', '-at_install')
class TestSedresLanguage(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ar = cls.env(context=dict(cls.env.context, lang=ARABIC))
        cls.rep = new_test_user(
            cls.env, 'sedres_lang_rep', groups='sales_team.group_sale_salesman', email='rep@sedres.example',
        )
        cls.arabic_customer = cls.env['res.partner'].create({
            'name': 'Najd Water', 'email': 'buyer@najdwater.example', 'lang': ARABIC,
        })
        cls.english_customer = cls.env['res.partner'].create({
            'name': 'Gulf Coatings', 'email': 'buyer@gulfcoatings.example', 'lang': 'en_US',
        })

    def test_english_by_default_and_arabic(self):
        installed = dict(self.env['res.lang'].get_installed())
        self.assertIn('en_US', installed)
        self.assertIn(ARABIC, installed)
        self.assertEqual(self.env['ir.default']._get('res.partner', 'lang'), 'en_US')
        self.assertEqual(self.rep.lang, 'en_US', "New users get English")
        customer = self.env['res.partner'].with_user(self.rep).with_context(lang=ARABIC).create({'name': 'Red Sea'})
        self.assertEqual(customer.lang, 'en_US', "A new customer is English, even when created in Arabic")

    def test_language_switch(self):
        Users = self.env['res.users'].with_user(self.rep)
        action = Users.sedres_switch_language()
        self.assertEqual(self.rep.lang, ARABIC)
        self.assertEqual(action['tag'], 'reload_context')
        Users.sedres_switch_language()
        self.assertEqual(self.rep.lang, 'en_US')

        self.arabic_customer.lang = 'en_US'
        self.env.ref('base.lang_ar').active = False
        with self.assertRaises(UserError):
            Users.sedres_switch_language()
        self.assertEqual(self.rep.lang, 'en_US')

    def test_screens_in_arabic(self):
        ref = self.ar.ref
        self.assertEqual(ref('sedres_sales.flow_sedres').name, 'من طلب عرض السعر إلى أمر البيع')
        self.assertEqual(ref('sedres_sales.step_go').name, 'إذن التنفيذ')
        self.assertEqual(ref('sedres_sales.tr_codes_ready').name, 'أكواد الأصناف جاهزة')
        self.assertEqual(ref('sedres_sales.role_sales_admin').name, 'إداري المبيعات')
        self.assertEqual(ref('sedres_sales.email_type_sds').name, 'طلب صحيفة بيانات السلامة (SDS)')
        self.assertEqual(ref('sedres_sales.menu_sedres_emails').name, 'رسائل البريد')
        self.assertEqual(ref('sedres_sales.menu_sedres_dashboard').name, 'لوحة المعلومات')
        dashboard = self.ar['board.board'].get_view(ref('sedres_sales.sedres_dashboard_view').id)['arch']
        self.assertIn('الاعتمادات المعلّقة', dashboard)
        fields = self.ar['sedres.email'].fields_get(['type_id', 'state', 'lead_id'])
        self.assertEqual(fields['type_id']['string'], 'النوع')
        self.assertEqual(fields['lead_id']['string'], 'الفرصة')
        self.assertEqual(dict(fields['state']['selection'])['open'], 'للإنجاز')
        arch = self.ar['sedres.email'].get_views([(False, 'form')])['views']['form']['arch']
        self.assertIn('إرسال بريد المبيعات', arch)
        with self.assertRaisesRegex(UserError, 'اختر سجلًا أولًا'):
            self.ar['sedres.email.send']._sedres_open_action(self.ar['sedres.email'])
        self.assertEqual(self.ar.ref('crm.stage_lead1').name, 'طلب عرض سعر جديد')
        self.assertEqual(self.ar.ref('sedres_sales.crm_stage_po_received').name, 'تم استلام أمر الشراء')

        self.assertEqual(self.env.ref('sedres_sales.step_go').name, 'Go Signal', "English stays English")

    def test_customer_emails_in_their_language(self):
        template = self.env.ref('sedres_sales.mail_template_email_followup')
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
            wizard = Form(self.env['sedres.email.send'].with_user(self.rep).with_context(
                lang=lang, default_res_model='sale.order', default_res_ids=order.ids,
            ))
            wizard.type_id = self.env.ref('sedres_sales.email_type_out_po_processing')
            self.assertTrue(wizard.subject.startswith(subject), wizard.subject)

    def test_every_text_has_its_arabic(self):
        po = [entry for entry in polib.pofile(file_path('sedres_sales/i18n/ar.po')) if entry.msgstr]
        translated = {entry.msgid for entry in po}
        # Texts of the Python code are only read from entries marked odoo-python.
        python = {entry.msgid for entry in po if 'odoo-python' in entry.comment}
        reader = TranslationModuleReader(self.env.cr, modules=['sedres_sales'])
        missing = sorted({
            source for module, ttype, name, _res_id, source, _value, comments in reader
            if module == 'sedres_sales' and source.strip()
            and source not in (python if 'odoo-python' in (comments or ()) else translated)
            and not (ttype == 'model' and name.split(',')[0] in DATA_MODELS)
        })
        self.assertFalse(missing, "Texts without Arabic: export the .pot and translate them in i18n/ar.po")
