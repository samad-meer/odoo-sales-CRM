import re

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

# The Outlook add-on signs in through this endpoint, "common" when it isn't set.
ENDPOINT_PARAMETER = 'microsoft_outlook.endpoint'
ENDPOINT = 'https://login.microsoftonline.com/%s/oauth2/v2.0/'
ENDPOINT_PATTERN = re.compile(r'https://login\.microsoftonline\.com/([^/]+)/oauth2/v2\.0/?')
TENANT_PATTERN = re.compile(r'[A-Za-z0-9][A-Za-z0-9.-]*')
DEFAULT_TENANT = 'common'


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    microsoft_outlook_tenant = fields.Char("Outlook Tenant")

    @api.model
    def get_values(self):
        values = super().get_values()
        endpoint = self.env['ir.config_parameter'].sudo().get_str(ENDPOINT_PARAMETER)
        match = ENDPOINT_PATTERN.fullmatch(endpoint)
        # Another endpoint (a national cloud, say) shows whole, and stays as it is.
        values['microsoft_outlook_tenant'] = match.group(1) if match else (endpoint or DEFAULT_TENANT)
        return values

    def set_values(self):
        endpoint = self._microsoft_outlook_endpoint(self.microsoft_outlook_tenant)
        super().set_values()
        self.env['ir.config_parameter'].sudo().set_str(ENDPOINT_PARAMETER, endpoint)

    @api.model
    def _microsoft_outlook_endpoint(self, tenant):
        """The sign-in endpoint of a tenant (False for the default one), or the
        endpoint itself when a whole one is given."""
        tenant = (tenant or '').strip()
        if not tenant or tenant == DEFAULT_TENANT:
            return False
        if tenant.startswith('https://') and ' ' not in tenant:
            return tenant if tenant.endswith('/') else tenant + '/'
        if TENANT_PATTERN.fullmatch(tenant):
            return ENDPOINT % tenant
        raise ValidationError(_(
            "“%s” is not an Outlook tenant: use common, organizations, consumers, "
            "or your organization's tenant ID or domain.", tenant))
