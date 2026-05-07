# Composition Contract

## Inputs

`compose_report` reads four arguments:

| Arg | What |
|---|---|
| `template.docx` | Word template with Jinja2 placeholders |
| `schema.yaml` | Field type declarations |
| `elements.yaml` | Field values (text / fragment path / image path) |
| `output.docx` | Where to write the final docx |

## Schema

Each field declares a `type`:

- `string`: a text value rendered into a `{{ field }}` placeholder
- `fragment`: a docx file path; its body is embedded at the placeholder
- `image`: an image file path; embedded at the placeholder as InlineImage

Optional flags:
- `required: false` — if missing or empty, the field is rendered as None (so `{% if field %}` blocks are dropped)
- `allow_empty: true` — required field may be an empty string

## Elements

`elements.yaml` is just `field_name: value`. For fragments and images, the value is a file path (relative paths are resolved from the working directory).

## Rendering rules

| field type | template syntax | rendered as |
|---|---|---|
| string | `{{ field }}` | text |
| fragment | `{{ field }}` | block-level: subdoc paragraphs/tables replace the placeholder paragraph |
| image | `{{ field }}` | inline image, default 15cm wide |

The composer auto-rewrites `{{ field }}` to `{{p field}}` for fragment fields so docxtpl strips the `<w:p>` wrapper at insertion. Templates do NOT need to use the `{{p ...}}` syntax explicitly.

## Jinja2 features

Anything docxtpl supports works:

- `{% if x %}...{% endif %}` — conditional rendering, used heavily for analyst guard blocks
- `{% for x in items %}...{% endfor %}` — repetition
- `{%tr ...%}`, `{%tc ...%}`, `{%p ...%}` — delete the surrounding row/cell/paragraph
- Filters: `{{ x | upper }}`, etc.

## Failure modes

- `FileNotFoundError`: template, fragment, or image file missing
- `ValueError`: schema/elements validation (required field missing, type unknown, duplicate keys, schema-extra fields)
- jinja2 rendering errors propagate from docxtpl
