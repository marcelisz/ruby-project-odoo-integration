{
    "name": "Inventory Viewer",
    "version": "18.0.1.0.0",
    "depends": ["base", "web"],
    "data": [
    	"security/groups.xml",
    	"security/ir.model.access.csv",
    	"views/wizard_views.xml",
    	"views/inventory_views.xml",
        "views/item_views.xml",
    ],
    "application": True,
    "installable": True,
    "license": "LGPL-3",
    "external_dependencies": {"python": ["requests"]},
}