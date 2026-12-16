from unittest.mock import patch

import polib

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged
from odoo.tools.misc import file_path
from odoo.tools.translate import TranslationModuleReader

from odoo.addons.mail_translate.tests.test_mail_translate import (
    ARABIC_BODY, ARABIC_SUBJECT, ENGLISH_BODY, ENGLISH_SUBJECT, QUOTE, FakeService, setup_translation,
)
from odoo.addons.mail_translate.tools import gemini_translator
from odoo.addons.sale_flow.tests.common import ARABIC, activate_language


@tagged('post_install', '-at_install')
class TestSaleEmailTranslate(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        activate_language(cls.env, ARABIC, ['mail_translate', 'sale_email_translate'])
        cls.rep = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': "Translate Rep", 'login': 'translate_rep', 'email': 'translate_rep@sales.example', 'lang': 'en_US',
            'group_ids': [Command.set([cls.env.ref('base.group_user').id,
                                       cls.env.ref('sale_flow.role_sales_rep').group_id.id])],
        })
        cls.email = cls.env['sale.email'].create({
            'name': ARABIC_SUBJECT, 'body': ARABIC_BODY + QUOTE, 'email_from': 'buyer@customer.example',
            'user_id': cls.rep.id,
        })

    def test_customer_email_translated_into_the_readers_language(self):
        email = self.email.with_user(self.rep)
        self.assertFalse(email.translation_enabled, "Not set up: no Translate")
        setup_translation(self.env)
        email.invalidate_recordset(['translation_enabled'])
        self.assertTrue(email.translation_enabled)

        service = FakeService(source_language='ar', subject="Quotation S00042", body="<p>Dear Mr. Ali,</p>")
        with patch.object(gemini_translator, 'translate', service):
            email.action_translate()
            email.action_translate()
        self.assertEqual(len(service.calls), 1, "Translated once, then kept on the email")
        self.assertIn(f"<subject>{ARABIC_SUBJECT}</subject>", service.calls[0]['text'])
        self.assertNotIn("we can deliver next week", service.calls[0]['text'], "Quoted earlier emails are left out")
        self.assertEqual(email.translated_subject, "Quotation S00042")
        self.assertIn('Dear Mr. Ali,', email.translated_body)
        self.assertIn('dir="ltr"', email.translated_body)
        self.assertIn("Earlier emails quoted in this one are not translated.", email.translated_body)
        self.assertEqual(email.translation_info, "Translated from Arabic into English (United States).")
        self.assertEqual(email.body, self.email.body, "The email itself is not changed")

        self.email.body = ARABIC_BODY
        self.assertFalse(email.translated_body, "A changed email loses its translation")
        self.assertFalse(email.translation_lang)

    def test_customer_email_in_the_readers_language(self):
        setup_translation(self.env)
        email = self.env['sale.email'].create({
            'name': ENGLISH_SUBJECT, 'body': ENGLISH_BODY, 'email_from': 'buyer@customer.example', 'user_id': self.rep.id,
        }).with_user(self.rep)
        with patch.object(gemini_translator, 'translate', FakeService(source_language='en')):
            with self.assertRaisesRegex(UserError, "already in English"):
                email.action_translate()
        self.assertFalse(email.translated_body)

    def test_arabic_reader(self):
        setup_translation(self.env)
        self.rep.lang = ARABIC
        email = self.env['sale.email'].create({
            'name': ENGLISH_SUBJECT, 'body': ENGLISH_BODY, 'email_from': 'buyer@customer.example', 'user_id': self.rep.id,
        }).with_user(self.rep).with_context(lang=ARABIC)
        with patch.object(gemini_translator, 'translate', FakeService(source_language='en')):
            email.action_translate()
        self.assertEqual(email.translation_lang, ARABIC)
        self.assertIn('dir="rtl"', email.translated_body)
        self.assertNotIn("Translated from", email.translation_info)
        self.assertIn("الإنجليزية", email.translation_info)

    def test_every_text_has_its_arabic(self):
        po = [entry for entry in polib.pofile(file_path('sale_email_translate/i18n/ar.po')) if entry.msgstr]
        translated = {entry.msgid for entry in po}
        reader = TranslationModuleReader(self.env.cr, modules=['sale_email_translate'])
        missing = sorted({
            source for module, _type, _name, _res_id, source, _value, _comments in reader
            if module == 'sale_email_translate' and source.strip() and source not in translated
        })
        self.assertFalse(missing, "Texts without Arabic: export the .pot and translate them in i18n/ar.po")
