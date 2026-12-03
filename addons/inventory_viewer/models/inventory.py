from odoo import api, fields, models


class InventoryViewer(models.Model):
    _name = "inventory.viewer"
    _description = "Imported inventory aggregates"
    _order = "name"

    name = fields.Char(required=True, readonly=True)
    remote_id = fields.Integer(required=True, index=True, readonly=True)
    api_token = fields.Char(
        groups="inventory_viewer.group_inventory_viewer_manager",
        copy=False,
    )
    items_count = fields.Integer(readonly=True)
    likes_count = fields.Integer(readonly=True)
    last_imported_at = fields.Datetime(readonly=True)

    field_ids = fields.One2many(
        "inventory.viewer.field",
        "inventory_id",
        string="Fields",
        readonly=True,
    )

    item_ids = fields.One2many(
        "inventory.viewer.item",
        "inventory_id",
        string="Items",
    )

    def action_new_item(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "New item",
            "res_model": "inventory.viewer.item",
            "view_mode": "form",
            "target": "current",
            "context": {"default_inventory_id": self.id},
        }

    _sql_constraints = [
        ("remote_id_uniq", "unique(remote_id)", "This inventory is already imported."),
    ]

class InventoryViewerField(models.Model):
    _name = "inventory.viewer.field"
    _description = "Imported inventory field"
    _order = "sequence, id"

    inventory_id = fields.Many2one(
        "inventory.viewer", required=True, ondelete="cascade"
    )
    remote_id = fields.Integer(required=True, readonly=True)
    name = fields.Char(required=True, readonly=True)
    field_type = fields.Selection(
        [
            ("single_line_text", "Single-line text"),
            ("multi_line_text", "Multi-line text"),
            ("number", "Number"),
            ("document", "Document/image link"),
            ("image", "Image"),
            ("boolean", "True/false"),
        ],
        required=True,
        readonly=True,
    )
    sequence = fields.Integer(default=10, readonly=True)
    statistics = fields.Json(readonly=True)
    statistics_summary = fields.Char(
        compute="_compute_statistics_summary",
        string="Summary",
    )

    @api.depends("field_type", "statistics")
    def _compute_statistics_summary(self):
        for field in self:
            stats = field.statistics or {}

            if field.field_type == "number":
                field.statistics_summary = (
                    f"Count: {stats.get('count', 0)} · "
                    f"Avg: {stats.get('average')} · "
                    f"Min: {stats.get('min')} · "
                    f"Max: {stats.get('max')}"
                )
            elif field.field_type == "boolean":
                field.statistics_summary = (
                    f"Yes: {stats.get('true', 0)} · "
                    f"No: {stats.get('false', 0)}"
                )
            elif field.field_type in ("document", "image"):
                field.statistics_summary = (
                    f"Provided: {stats.get('count', 0)}"
                )
            else:
                frequent = stats.get("frequent") or []
                field.statistics_summary = " · ".join(
                    f"{value} ({count})" for value, count in frequent
                )

    _sql_constraints = [
        (
            "inventory_field_uniq",
            "unique(inventory_id, remote_id)",
            "This field is already imported.",
        ),
    ]