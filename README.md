# magic-cards-library

Community template library for **Magic Cards** – a WYSIWYG card designer for Home Assistant. Browse, download and share ready-made cards and objects.

## How it works

- Each template is a single `.json` file exported from the Magic Cards editor (**Library → Export**).
- Templates live in `templates/<author>/<id>/template.json`, with an optional `preview.png`.
- `index.json` is the catalog the card reads. It is generated automatically; do not edit it by hand.
- The format is described by [`schema/template.schema.json`](schema/template.schema.json).

## Using a template

Open the Magic Cards editor → **Library**. Downloaded templates go through the normal import, which shows a preview, lets you pick your own entities and asks for consent when a template contains code (`[[[ ]]]`) or risky actions.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Each template carries its own license in `meta.license`. Repository tooling and schema are released under the MIT license unless stated otherwise.
