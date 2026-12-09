import re
from datetime import date

import polib

from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tools import BinaryBytes, file_open, file_path
from odoo.tools.translate import TranslationModuleReader

ARABIC = 'ar_001'


@tagged('post_install', '-at_install')
class TestLoginBranding(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        with file_open('web/static/img/nologo.png', 'rb') as logo:
            cls.company.write({
                'name': "Branding Test Company",
                'logo': BinaryBytes(logo.read(), 'logo.png'),
                'primary_color': '#123456',
                'secondary_color': '#abcdef',
                'report_header': '<p>Solutions for tests</p>',
                'website': 'https://www.branding-test.example/',
                'email': 'hello@branding-test.example',
                'phone': '+966 11 000 0000',
            })

    def _page(self, url='/web/login', **headers):
        response = self.url_open(url, headers=headers)
        self.assertEqual(response.status_code, 200)
        return response.text

    def test_login_page_in_the_company_branding(self):
        page = self._page()
        self.assertIn('<title>Branding Test Company</title>', page)
        self.assertIn('--o-login-primary: #123456; --o-login-secondary: #abcdef;', page)
        self.assertRegex(page, r'class="o_login_brand_name">Branding Test Company<')
        self.assertIn('Solutions for tests', page)
        # The logo is on the panel; the card's own is hidden.
        self.assertRegex(page, rf'class="o_login_brand_logo">\s*<img src="/web/image/res.company/{self.company.id}/logo/0x160"')
        self.assertIn('class="o_login_logo d-none"', page)
        self.assertIn(f'© {date.today().year} Branding Test Company', page)
        self.assertIn('Welcome', page)
        self.assertIn('Log in to your account', page)
        # Odoo's own form is still whole inside the new layout.
        self.assertIn('oe_login_form', page)
        self.assertIn('name="csrf_token"', page)
        self.assertIn('name="password"', page)

    def test_company_contact_on_the_panel(self):
        page = self._page()
        self.assertIn('href="https://www.branding-test.example/"', page)
        self.assertIn('www.branding-test.example<', page)
        self.assertIn('href="mailto:hello@branding-test.example"', page)
        self.assertIn('href="tel:+966 11 000 0000"', page)

    def test_company_without_colors_tagline_contact_or_logo(self):
        self.company.write({
            'primary_color': False, 'secondary_color': False, 'report_header': False,
            'website': False, 'email': False, 'phone': False, 'logo': False,
        })
        self.assertTrue(self.company.uses_default_logo)
        page = self._page()
        self.assertIn('--o-login-primary: #714B67;', page)
        self.assertNotIn('--o-login-secondary', page)
        self.assertNotIn('o_login_brand_tagline', page)
        self.assertNotIn('o_login_brand_contact', page)
        self.assertNotIn('o_login_brand_logo', page)
        self.assertRegex(page, r'class="o_login_brand_name">Branding Test Company<')

    def test_logging_in_through_the_page(self):
        new_test_user(self.env, 'branding_user', password='branding_user_password')
        page = self._page()
        csrf_token = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
        response = self.url_open('/web/login', data={
            'login': 'branding_user', 'password': 'branding_user_password', 'csrf_token': csrf_token,
        })
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('oe_login_form', response.text, "The user should be logged in, not back on the form")
        self.assertTrue(response.url.endswith('/odoo'), response.url)

    def test_pages_sharing_the_login_layout(self):
        if self.env['ir.module.module']._get('auth_signup').state != 'installed':
            self.skipTest("Reset password comes with auth_signup")
        self.env['ir.config_parameter'].sudo().set_str('auth_signup.reset_password', 'True')
        page = self._page('/web/reset_password')
        self.assertIn('o_login_branding', page)
        self.assertIn('Branding Test Company', page)

    def test_login_page_in_arabic(self):
        self.env['res.lang']._activate_lang(ARABIC)
        self.env['ir.module.module']._get('web_login_branding')._update_translations([ARABIC])
        page = self._page(**{'Accept-Language': 'ar-001'})
        self.assertIn('dir="rtl"', page)
        self.assertIn('مرحباً بك', page)
        self.assertIn('سجّل الدخول إلى حسابك', page)

    def test_every_text_has_its_arabic(self):
        po = [entry for entry in polib.pofile(file_path('web_login_branding/i18n/ar.po')) if entry.msgstr]
        translated = {entry.msgid for entry in po}
        reader = TranslationModuleReader(self.env.cr, modules=['web_login_branding'])
        missing = sorted({
            source for module, _type, _name, _res_id, source, _value, _comments in reader
            if module == 'web_login_branding' and source.strip() and source not in translated
        })
        self.assertFalse(missing, "Texts without Arabic: export the .pot and translate them in i18n/ar.po")
