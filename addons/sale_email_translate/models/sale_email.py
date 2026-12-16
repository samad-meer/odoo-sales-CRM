from odoo import models


class SaleEmail(models.Model):
    _name = 'sale.email'
    _inherit = ['sale.email', 'mail.translation.mixin']
    _translation_subject_field = 'name'
    _translation_body_field = 'body'
