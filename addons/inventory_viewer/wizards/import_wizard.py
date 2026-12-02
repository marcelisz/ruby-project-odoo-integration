import requests
from odoo import fields, models
from odoo.exceptions import UserError


class InventoryImportWizard(models.TransientModel):
    _name = "inventory.viewer.import.wizard"
    _description = "Import inventory aggregates"

    api_token = fields.Char(
        string="API token",
        required=True,
        help="Generate this token in the Settings tab in the Inventory page.",
    )

    def action_import(self):
        base_url = self.env["ir.config_parameter"].sudo().get_param(
            "inventory_viewer.api_base_url"
        )
        if not base_url:
            raise UserError("Set inventory_viewer.api_base_url first.")

        try:
            response = requests.get(
                f"{base_url.rstrip('/')}/api/v1/inventory/aggregates",
                headers={
                    "Authorization": f"Bearer {self.api_token.strip()}",
                    "Accept": "application/json",
                },
                timeout=20,
            )
        except requests.RequestException as error:
            raise UserError(f"Could not reach the API: {error}")

        if response.status_code == 401:
            raise UserError("The API token is invalid or has been regenerated.")
        if response.status_code != 200:
            raise UserError(f"Inventory API returned HTTP {response.status_code}.")

        data = response.json()
        self._upsert_inventory(data, self.api_token.strip())

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": "Import complete",
                "message": data["inventory"]["title"],
                "type": "success",
                "sticky": False,
            },
        }

    def _upsert_inventory(self, data, token):
        inventory = self.env["inventory.viewer"].search(
            [("remote_id", "=", data["inventory"]["id"])],
            limit=1,
        )

        values = {
            "remote_id": data["inventory"]["id"],
            "name": data["inventory"]["title"],
            "items_count": data.get("items_count", 0),
            "likes_count": data.get("likes_count", 0),
            "last_imported_at": fields.Datetime.now(),
            "api_token": token,
        }

        if inventory:
            inventory.write(values)
        else:
            inventory = inventory.create(values)

        remote_field_ids = []

        for index, field_data in enumerate(data["fields"]):
            remote_field_ids.append(field_data["id"])

            field_values = {
                "name": field_data["title"],
                "field_type": field_data["field_type"],
                "sequence": index * 10,
                "statistics": field_data["statistics"],
            }

            field = inventory.field_ids.filtered(
                lambda candidate: candidate.remote_id == field_data["id"]
            )

            if field:
                field.write(field_values)
            else:
                inventory.field_ids.create(
                    dict(
                        field_values,
                        inventory_id=inventory.id,
                        remote_id=field_data["id"],
                    )
                )

        inventory.field_ids.filtered(
            lambda candidate: candidate.remote_id not in remote_field_ids
        ).unlink()