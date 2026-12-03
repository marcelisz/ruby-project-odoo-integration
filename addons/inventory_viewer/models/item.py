import requests
import json
import logging

_logger = logging.getLogger(__name__)

from odoo import api, fields, models
from odoo.exceptions import UserError


class InventoryViewerItem(models.Model):
    _name = "inventory.viewer.item"
    _description = "Inventory item staged for export"
    _order = "id desc"
    _rec_name = "custom_id"

    inventory_id = fields.Many2one(
        "inventory.viewer",
        required=True,
        ondelete="cascade",
        readonly=True,
    )
    custom_id = fields.Char(string="Custom ID")
    remote_item_id = fields.Integer(readonly=True)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("exported", "Exported"),
            ("error", "Error"),
        ],
        default="draft",
        readonly=True,
    )
    error = fields.Text(readonly=True)
    value_ids = fields.One2many(
        "inventory.viewer.value",
        "item_id",
        string="Field values",
    )
    values_json = fields.Text(
        string="Values",
        default="{}",
        help="JSON object mapping remote field IDs to values.",
    )
    field_help = fields.Text(
        string="Available fields",
        compute="_compute_field_help",
    )

    @api.model
    def default_get(self, fields_list):
        result = super().default_get(fields_list)
        inventory_id = self.env.context.get("default_inventory_id")

        if inventory_id:
            inventory_fields = self.env["inventory.viewer.field"].search(
                [("inventory_id", "=", inventory_id)]
            )
            result["values_json"] = json.dumps(
                {
                    str(field.remote_id): (
                        False if field.field_type == "boolean" else ""
                    )
                    for field in inventory_fields
                },
                indent=2,
            )

        return result

    def action_export(self):
        self.ensure_one()

        if self.remote_item_id:
            raise UserError("This item has already been exported.")

        if not self.inventory_id.api_token:
            raise UserError("The imported inventory has no API token.")

        base_url = self.env["ir.config_parameter"].sudo().get_param(
            "inventory_viewer.api_base_url"
        )
        if not base_url:
            raise UserError("Set inventory_viewer.api_base_url first.")

        payload = {
            "item": {
                "custom_id": self.custom_id or "",
                "field_values": self._field_values_for_api(),
            }
        }

        _logger.info("Inventory export payload for item %s: %s", self.id, payload)
        
        try:
            response = requests.post(
                f"{base_url.rstrip('/')}/api/v1/inventory/items",
                json=payload,
                headers={
                    "Authorization": f"Bearer {self.inventory_id.api_token}",
                    "Accept": "application/json",
                },
                timeout=20,
            )
        except requests.RequestException as error:
            message = f"Could not reach the project API: {error}"
            self.write({"state": "error", "error": message})
            return self._notify("Export failed", message, "danger")

        if response.status_code not in (200, 201):
            message = self._response_error(response)
            self.write({"state": "error", "error": message})
            return self._notify("Export failed", message, "danger")

        body = response.json()
        remote_item = body.get("item") or {}
        remote_id = remote_item.get("id")

        if not remote_id:
            message = "The API returned no item id."
            self.write({"state": "error", "error": message})
            return self._notify("Export failed", message, "danger")

        self.write(
            {
                "state": "exported",
                "remote_item_id": remote_id,
                "custom_id": remote_item.get("custom_id") or self.custom_id,
                "error": False,
            }
        )
        return self._notify(
            "Export complete",
            f"Item {self.custom_id} was created in the project application.",
            "success",
        )

    def action_load_value_rows(self):
        self.ensure_one()

        existing_field_ids = self.value_ids.mapped("field_id").ids

        for field in self.inventory_id.field_ids:
            if field.id not in existing_field_ids:
                self.env["inventory.viewer.value"].create(
                    {
                        "item_id": self.id,
                        "field_id": field.id,
                    }
                )

        return True

    def _field_values_for_api(self):
        try:
            values = json.loads(self.values_json or "{}")
        except (TypeError, ValueError):
            raise UserError("Values must be valid JSON.")

        if not isinstance(values, dict):
            raise UserError("Values must be a JSON object.")

        return values

    @api.depends("inventory_id")
    def _compute_field_help(self):
        for item in self:
            if not item.inventory_id:
                item.field_help = ""
                continue

            item.field_help = "\n".join(
                f"{field.remote_id} = {field.name} ({field.field_type})"
                for field in item.inventory_id.field_ids
            )

    def _response_error(self, response):
        try:
            body = response.json()
        except ValueError:
            return response.text[:1000] or f"HTTP {response.status_code}"

        errors = body.get("errors")
        if isinstance(errors, list):
            return "; ".join(str(error) for error in errors)

        return body.get("error") or f"HTTP {response.status_code}"

    def _notify(self, title, message, notification_type):
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": title,
                "message": message,
                "type": notification_type,
                "sticky": False,
            },
        }