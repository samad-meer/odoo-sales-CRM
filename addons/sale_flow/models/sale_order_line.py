from odoo import api, fields, models

PRICE_STATUS = [
    ('listed', "Price List"),
    ('unlisted', "Not in Price List"),
    ('changed', "Changed"),
    ('approved', "Approved"),
]


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    sale_flow_price_status = fields.Selection(
        PRICE_STATUS, string="Price Check", compute='_compute_sale_flow_price_status',
        help="Price List: the price list's price. Not in Price List: the price list has no rule "
             "for this product. Changed: the price or discount differs from the price list. "
             "Approved: this price was approved.",
    )
    sale_flow_price_approved = fields.Boolean(string="Price Approved", copy=False)
    # Net unit price (after discount) that was approved. If the
    # price or discount changes afterwards, the line needs approval again.
    sale_flow_approved_price = fields.Float(string="Approved Price", digits='Product Price', copy=False)

    def _sale_flow_is_checked(self):
        """Lines whose price is checked: product lines of orders whose sales flow
        approves prices."""
        self.ensure_one()
        return bool(
            self.order_id.sale_flow_id.price_approval
            and self.product_id
            and not self.display_type
            and not self.is_downpayment
            and not self.combo_item_id
            and self.product_id.type != 'combo'
        )

    def _sale_flow_net_price(self):
        self.ensure_one()
        return self.price_unit * (1.0 - (self.discount or 0.0) / 100.0)

    def _sale_flow_pricelist_net_price(self):
        """The net unit price the price list gives this line, as Odoo would fill it in
        (same tax adaptation as sale.order.line._reset_price_unit)."""
        self.ensure_one()
        line = self.with_company(self.company_id)
        price = line._get_pricelist_price()
        taxes = line.product_id.taxes_id._filter_taxes_by_company(line.company_id)
        price = line.product_id._get_tax_included_unit_price_from_price(
            price,
            product_taxes=taxes,
            fiscal_position=line.order_id.fiscal_position_id,
            document_tax_mode=line.document_tax_mode,
        )
        return line.product_id._adapt_price_unit_to_document_tax_mode(
            price, taxes, line.product_uom_id, line.document_tax_mode,
        )

    def _sale_flow_same_price(self, price_a, price_b):
        """Equal within the currency's rounding, or 0.01% of the price: a price list
        discount is stored with 2 decimals, so the line's net price can be a hair off."""
        self.ensure_one()
        currency = self.currency_id or self.company_id.currency_id
        tolerance = max(currency.rounding, abs(price_b) * 1e-4)
        return abs(price_a - price_b) <= tolerance

    @api.depends(
        'product_id', 'product_uom_id', 'product_uom_qty', 'price_unit', 'discount',
        'pricelist_item_id', 'display_type', 'is_downpayment',
        'sale_flow_price_approved', 'sale_flow_approved_price',
        'order_id.sale_flow_id.price_approval', 'order_id.sale_flow_id.approve_unlisted',
        'order_id.pricelist_id', 'order_id.fiscal_position_id',
    )
    def _compute_sale_flow_price_status(self):
        for line in self:
            if not line._sale_flow_is_checked():
                line.sale_flow_price_status = False
                continue
            net = line._sale_flow_net_price()
            unlisted = not line.pricelist_item_id and line.order_id.sale_flow_id.approve_unlisted
            changed = not line._sale_flow_same_price(net, line._sale_flow_pricelist_net_price())
            if not unlisted and not changed:
                line.sale_flow_price_status = 'listed'
            elif line.sale_flow_price_approved and line._sale_flow_same_price(net, line.sale_flow_approved_price):
                line.sale_flow_price_status = 'approved'
            else:
                line.sale_flow_price_status = 'unlisted' if unlisted else 'changed'

    def _sale_flow_needs_price_approval(self):
        return self.filtered(lambda line: line.sale_flow_price_status in ('unlisted', 'changed'))
