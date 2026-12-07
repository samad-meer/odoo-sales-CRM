from unittest.mock import patch

from odoo.tests import TransactionCase, tagged

from .common import ARABIC, activate_language, untranslated_texts

# Records an admin may rename in the database: their texts aren't checked against ar.po.
DATA_MODELS = {
    'sale.flow', 'sale.flow.step', 'sale.flow.transition', 'sale.flow.role',
    'mail.template', 'mail.activity.type',
}


@tagged('post_install', '-at_install')
class TestSaleFlowArabic(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        activate_language(cls.env, ARABIC, ['crm', 'sale_flow'])
        cls.ar = cls.env(context=dict(cls.env.context, lang=ARABIC))

    def test_screens_in_arabic(self):
        ref = self.ar.ref
        self.assertEqual(ref('sale_flow.flow_rfq_to_sale_order').name, 'من طلب عرض السعر إلى أمر البيع')
        self.assertEqual(ref('sale_flow.step_go').name, 'إذن التنفيذ')
        self.assertEqual(ref('sale_flow.tr_codes_ready').name, 'أكواد الأصناف جاهزة')
        self.assertEqual(ref('sale_flow.role_sales_admin').name, 'إداري المبيعات')
        self.assertEqual(ref('sale_flow.menu_sale_flow_dashboard').name, 'لوحة المعلومات')
        dashboard = self.ar['board.board'].get_view(ref('sale_flow.sale_flow_dashboard_view').id)['arch']
        self.assertIn('الاعتمادات المعلّقة', dashboard)
        fields = self.ar['sale.order'].fields_get(['sale_flow_step_id', 'sale_flow_next_user_id'])
        self.assertEqual(fields['sale_flow_step_id']['string'], 'مرحلة المبيعات')
        self.assertEqual(fields['sale_flow_next_user_id']['string'], 'بانتظار')

        self.assertEqual(self.env.ref('sale_flow.step_go').name, 'Go Signal', "English stays English")

    def test_crm_stages_in_arabic(self):
        """The standard stages the starting flow renamed get the flow's names in a
        language activated after the module was installed, not CRM's own names."""
        self.assertEqual(self.ar.ref('crm.stage_lead1').name, 'طلب عرض سعر جديد')
        self.assertEqual(self.ar.ref('crm.stage_lead2').name, 'إعداد عرض السعر')
        self.assertEqual(self.ar.ref('crm.stage_lead3').name, 'أُرسل عرض السعر')
        self.assertEqual(self.ar.ref('sale_flow.crm_stage_po_received').name, 'تم استلام أمر الشراء')
        self.assertEqual(self.env.ref('crm.stage_lead1').name, 'New RFQ')

    def test_crm_stages_named_without_english(self):
        """A database created in another language only (English not active) gets the
        English names too: they are what a language activated later starts from."""
        stage = self.env.ref('crm.stage_lead1')
        stage.with_context(lang='en_US').name = 'New'
        Lang = type(self.env['res.lang'])
        with patch.object(Lang, 'get_installed', lambda self: [(ARABIC, 'Arabic')]):
            self.env['crm.stage']._sale_flow_setup_stages()
        self.assertEqual(stage.with_context(lang='en_US').name, 'New RFQ')
        self.assertEqual(stage.with_context(lang=ARABIC).name, 'طلب عرض سعر جديد')

    def test_every_text_has_its_arabic(self):
        missing = untranslated_texts(self.env, 'sale_flow', 'ar', DATA_MODELS)
        self.assertFalse(missing, "Texts without Arabic: export the .pot and translate them in i18n/ar.po")
