# Template: Singing River Honda (Honda A3 Figma layout)

Use for a new Singing River Honda MLP whose Figma follows the same Honda A3 layout (CR-V, Civic, Passport...).
Set `"template": "honda-singing-river"` in project.json, then run new_project.py: it copies these files into tools/
(names filled in from project.json). The generator, CSS and JS only get copied when the project has none yet;
the three QA scripts in qa/ are always replaced with these versions, because they match this template's class names
(dots `-dots span`, arrows `-arw-next/-arw-prev`, Discover cards `-dc`, disclaimer subtitle `-dsc__sub`).

gen.py still names the Civic Hatchback in its docstring and reads THIS page's Figma, brief and content doc - adapt the
section list to the new Figma; never copy the Civic's copy, photos, prices or links.
Font: Avenir Next -> Nunito Sans, Medium 500 -> 600, Bold 700 -> 700 (template.json font_subs).
