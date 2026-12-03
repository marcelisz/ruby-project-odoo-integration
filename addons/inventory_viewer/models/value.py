from odoo import api, fields, models
from odoo.exceptions import ValidationError


class InventoryViewerValue(models.Model):
    _name = "inventory.viewer.value"
    _description = "Value of an inventory item"

    item_id = fields.Many2one(
        "inventory.viewer.item",
        required=True,
        ondelete="cascade",
    )
    field_id = fields.Many2one(
        "inventory.viewer.field",
        required=True,
        ondelete="cascade",
    )
    field_type = fields.Selection(
        related="field_id.field_type",
        string="Type",
        readonly=True,
    )
    value_text = fields.Char(string="Text / URL")
    value_number = fields.Float(string="Number")
    value_boolean = fields.Boolean(string="Boolean")

    _sql_constraints = [
        (
            "item_field_uniq",
            "unique(item_id, field_id)",
            "Each field can have only one value per item.",
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        cleaned = [
            values
            for values in vals_list
            if values.get("field_id")
        ]
    
        if not cleaned:
            return self.browse()
    
        return super().create(cleaned)